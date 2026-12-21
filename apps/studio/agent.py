"""OBS WebSocket v5 agent. Run beside OBS. Stream and recording stay under local control."""

import base64
import getpass
import hashlib
import json
import os
import time
import uuid
from urllib.parse import parse_qs, urlparse

import httpx
from websockets.exceptions import WebSocketException
from websockets.sync.client import connect

from . import obs_tools
from .rules import SCENES


def encode(value):
    return base64.b64encode(hashlib.sha256(value.encode()).digest()).decode()


def identify(ws, password):
    hello = json.loads(ws.recv(timeout=4))
    if hello["op"] != 0:
        raise ValueError("Expected OBS Hello")
    auth = hello["d"].get("authentication")
    data = {"rpcVersion": 1, "eventSubscriptions": 0}
    if auth:
        data["authentication"] = encode(
            encode(password + auth["salt"]) + auth["challenge"]
        )
    ws.send(json.dumps({"op": 1, "d": data}))
    if json.loads(ws.recv(timeout=4))["op"] != 2:
        raise PermissionError("OBS rejected connection")


class OBSRequestError(ValueError):
    pass


def verify_invite(api, match, board=None):
    kind, headers = "agent", {}
    if board:
        token = parse_qs(urlparse(board).fragment)["access"][0]
        kind, headers = "overlay", {"Authorization": "Bearer " + token}
    res = api.get("obs/invite/" + kind, headers=headers)
    if (
        res.status_code in (401, 403, 404)
        or res.raise_for_status().json()["match"] != match
    ):
        label = "Табло" if board else "Управление OBS"
        raise PermissionError(f"Получите новую ссылку «{label}» для текущего матча.")


def request(ws, method, **payload):
    key = uuid.uuid4().hex
    ws.send(
        json.dumps(
            {
                "op": 6,
                "d": {"requestId": key, "requestType": method, "requestData": payload},
            }
        )
    )
    reply = json.loads(ws.recv(timeout=4))
    data = reply["d"]
    if (
        reply["op"] != 7
        or data["requestId"] != key
        or data["requestStatus"]["result"] is not True
    ):
        code = data.get("requestStatus", {}).get("code", "?")
        raise OBSRequestError(f"OBS не выполнил {method} (код {code}).")
    return data.get("responseData", {})


def sync(ws, api, endpoint, match, scenes, replay=None, preview=False):
    program = request(ws, "GetCurrentProgramScene")["currentProgramSceneName"]
    actual = next((key for key, name in scenes.items() if name == program), None)
    recording = request(ws, "GetRecordStatus")
    state = {
        "match": match,
        "scene": actual or "",
        "stream": request(ws, "GetStreamStatus")["outputActive"],
        "record": recording["outputActive"],
        "duration": recording.get("outputDuration"),
    }

    def call(method, **kw):
        return request(ws, method, **kw)

    if replay:
        try:
            enabled = call("GetReplayBufferStatus")["outputActive"]
        except (ValueError, KeyError):
            enabled = False
        state.update(
            buffer=enabled,
            saved=replay.saved,
            replaying=bool(replay.started),
            issue=replay.issue,
        )
    if preview and (actual or program == obs_tools.REPLAY):
        try:
            image = call(
                "GetSourceScreenshot",
                sourceName=program,
                imageFormat="jpg",
                imageWidth=640,
                imageHeight=360,
                imageCompressionQuality=55,
            )["imageData"].split(",", 1)[-1]
            if len(image) < 180000:
                state["preview"] = image
        except (ValueError, KeyError):
            pass
    res = api.post(endpoint, json=state)
    if res.status_code in (401, 403, 409):
        raise PermissionError("Проверьте доступ и ID карты.")
    plan = res.raise_for_status().json()
    if plan["match"] != match:
        raise PermissionError("Карта сменилась.")
    if replay:
        try:
            if replay.advance(call, plan, program, enabled, scenes):
                return
        except ValueError:
            replay.issue = "Проверьте буфер и источник повтора в OBS."
            replay.started = replay.deadline = 0
    if plan["wait"] <= 0 and actual != plan["scene"]:
        request(ws, "SetCurrentProgramScene", sceneName=scenes[plan["scene"]])


def main():
    guided = not os.getenv("STUDIO_AGENT_KEY") or os.getenv("STUDIO_INVITE")
    if guided:
        from .network import invitation

        _, match, api = invitation(("agent",))
        endpoint = "obs"
    else:
        cup = os.environ["STUDIO_CUP"]
        match = os.environ["STUDIO_MATCH"]
        token = os.environ["STUDIO_AGENT_KEY"]
        base = os.environ["STUDIO_URL"].rstrip("/")
        parsed = urlparse(base)
        if parsed.scheme != "https" and parsed.hostname not in (
            "127.0.0.1",
            "localhost",
        ):
            raise ValueError("Нужен адрес Studio с HTTPS.")
        api = httpx.Client(
            timeout=4, headers={"Authorization": "Bearer " + token}, trust_env=False
        )
        endpoint = base + "/cups/" + cup + "/obs"
    password = os.getenv("STUDIO_OBS_PASSWORD") or getpass.getpass(
        "Пароль OBS WebSocket > "
    )
    scenes = {s: ("STK • " + s if guided else s) for s in SCENES}
    scenes.update(json.loads(os.getenv("STUDIO_SCENES", "{}")))
    if set(scenes) != set(SCENES) or len(set(scenes.values())) != len(SCENES):
        raise ValueError("Проверьте названия сцен.")
    setup = (
        guided
        and input(
            "Подготовить сцены STK в OBS? Введите 1 для настройки, Enter для готовых сцен > "
        ).strip()
        == "1"
    )
    preview = os.getenv("STUDIO_OBS_PREVIEW") == "1"
    if guided and not preview:
        preview = (
            input(
                "Показывать кадры программы организатору, режиссёру и оператору? 1 — да, Enter — нет > "
            ).strip()
            == "1"
        )
    replay = obs_tools.Replays()
    with api:
        local = None
        if guided and api.base_url.scheme == "https":
            from .relay import start

            local = start(api)
        while True:
            try:
                with connect(
                    "ws://127.0.0.1:4455", open_timeout=4, close_timeout=2, proxy=None
                ) as ws:
                    identify(ws, password)
                    if setup:
                        verify_invite(api, match)

                        def call(method, **kw):
                            return request(ws, method, **kw)

                        try:
                            board = obs_tools.board_url(
                                getpass.getpass("Вставьте ссылку «Табло» > ").strip(),
                                api.base_url,
                            )
                        except ValueError as e:
                            raise SystemExit(str(e))
                        verify_invite(api, match, board)
                        if local:
                            board = board.replace(
                                local.origin, "http://" + local.host, 1
                            )
                        names = [
                            i["inputName"]
                            for i in call("GetInputList")["inputs"]
                            if i["inputKind"]
                            in (
                                "window_capture",
                                "game_capture",
                                "monitor_capture",
                                "dshow_input",
                                "xcomposite_input",
                                "pipewire-screen-capture-source",
                                "ndi_source",
                            )
                        ]
                        for i, name in enumerate(names):
                            print(i + 1, name)
                        selected = input(
                            "Номер источника игры, Enter для ручной настройки > "
                        ).strip()
                        if selected and (
                            not selected.isdecimal()
                            or not 1 <= int(selected) <= len(names)
                        ):
                            raise SystemExit("Неверный номер источника.")
                        obs_tools.prepare(
                            call,
                            scenes,
                            board,
                            names[int(selected) - 1] if selected else None,
                        )
                        setup = False
                        print(
                            "Сцены готовы. Проверьте захват игры и запустите буфер повтора в OBS."
                        )
                    print("Подключено к OBS. Эфир и запись запускаются вручную.")
                    while True:
                        sync(ws, api, endpoint, match, scenes, replay, preview)
                        time.sleep(1)
            except PermissionError as e:
                raise SystemExit(str(e))
            except OBSRequestError as e:
                print(str(e), "Проверьте настройки OBS. Повтор через 3 с.", flush=True)
                time.sleep(3)
            except (
                httpx.HTTPError,
                WebSocketException,
                OSError,
                ValueError,
                KeyError,
                TypeError,
            ) as e:
                print(
                    "Нет связи с OBS или Studio.",
                    type(e).__name__,
                    "Повтор через 3 с.",
                    flush=True,
                )
                time.sleep(3)


if __name__ == "__main__":
    main()
