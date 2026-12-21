"""Only modify explicitly provisioned scenes. Never start a stream or recording."""

import time
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

REPLAY = "STK • Повтор"
PLAYER = "STK • Клип"
BOARD = "STK • Табло"


def board_url(url, base):
    link = urlsplit(url)
    target = urlsplit(str(base))
    if (
        (link.scheme, link.netloc) != (target.scheme, target.netloc)
        or link.path != "/"
        or parse_qs(link.query).get("source") != ["obs"]
        or parse_qs(link.query).get("cup") != [target.path.strip("/").split("/")[-1]]
        or not parse_qs(link.fragment).get("access")
    ):
        raise ValueError("Нужна ссылка «Табло» от этой Studio и турнира.")
    return url


def prepare(call, scenes, url, game):
    if (
        call("GetStreamStatus")["outputActive"]
        or call("GetRecordStatus")["outputActive"]
    ):
        raise ValueError("Подготовьте OBS до запуска эфира и записи.")
    video = call("GetVideoSettings")
    width, height = video["baseWidth"], video["baseHeight"]

    def fit(scene, item):
        call(
            "SetSceneItemTransform",
            sceneName=scene,
            sceneItemId=item,
            sceneItemTransform={
                "positionX": 0,
                "positionY": 0,
                "alignment": 5,
                "boundsType": "OBS_BOUNDS_SCALE_INNER",
                "boundsWidth": width,
                "boundsHeight": height,
                "boundsAlignment": 0,
            },
        )

    existing = {s["sceneName"] for s in call("GetSceneList")["scenes"]}
    inputs = {i["inputName"]: i["inputKind"] for i in call("GetInputList")["inputs"]}
    if game and game not in inputs:
        raise ValueError("Источник игры не найден.")
    for scene in [*scenes.values(), REPLAY]:
        if scene not in existing:
            call("CreateScene", sceneName=scene)
    for code, scene in scenes.items():
        items = {
            i["sourceName"]: i
            for i in call("GetSceneItemList", sceneName=scene)["sceneItems"]
        }
        if code in ("game", "duel") and game and game not in items:
            created = call(
                "CreateSceneItem",
                sceneName=scene,
                sourceName=game,
                sceneItemEnabled=True,
            )
            fit(scene, created["sceneItemId"])
        settings = {
            "url": url,
            "width": 1920,
            "height": 1080,
            "shutdown": False,
            "restart_when_active": False,
        }
        if BOARD not in inputs:
            call(
                "CreateInput",
                sceneName=scene,
                inputName=BOARD,
                inputKind="browser_source",
                inputSettings=settings,
                sceneItemEnabled=True,
            )
            inputs[BOARD] = "browser_source"
        else:
            if inputs[BOARD] != "browser_source":
                raise ValueError("Имя STK • Табло занято.")
            if BOARD not in items:
                call(
                    "CreateSceneItem",
                    sceneName=scene,
                    sourceName=BOARD,
                    sceneItemEnabled=True,
                )
        items = call("GetSceneItemList", sceneName=scene)["sceneItems"]
        board = next(i for i in items if i["sourceName"] == BOARD)
        fit(scene, board["sceneItemId"])
        call(
            "SetSceneItemIndex",
            sceneName=scene,
            sceneItemId=board["sceneItemId"],
            sceneItemIndex=len(items) - 1,
        )
        call(
            "SetSceneItemEnabled",
            sceneName=scene,
            sceneItemId=board["sceneItemId"],
            sceneItemEnabled=True,
        )
    call("SetInputSettings", inputName=BOARD, inputSettings=settings, overlay=True)
    if PLAYER not in inputs:
        call(
            "CreateInput",
            sceneName=REPLAY,
            inputName=PLAYER,
            inputKind="ffmpeg_source",
            inputSettings={
                "is_local_file": True,
                "looping": False,
                "restart_on_activate": True,
                "clear_on_media_end": True,
            },
            sceneItemEnabled=True,
        )
    elif inputs[PLAYER] != "ffmpeg_source":
        raise ValueError("Имя STK • Клип занято.")
    elif not any(
        i["sourceName"] == PLAYER
        for i in call("GetSceneItemList", sceneName=REPLAY)["sceneItems"]
    ):
        call(
            "CreateSceneItem",
            sceneName=REPLAY,
            sourceName=PLAYER,
            sceneItemEnabled=True,
        )

    player = next(
        i
        for i in call("GetSceneItemList", sceneName=REPLAY)["sceneItems"]
        if i["sourceName"] == PLAYER
    )
    fit(REPLAY, player["sceneItemId"])


class Replays:
    def __init__(self):
        self.mark = self.saved = self.played = self.file = self.issue = ""
        self.started = 0

        self.before = None
        self.deadline = 0

    def advance(self, call, plan, program, enabled, scenes):
        now = time.monotonic()
        mark = plan.get("save")
        if mark and mark != self.mark:
            self.mark = mark
            self.saved = self.file = self.issue = ""
            self.deadline = 0
            if enabled:
                self.before = call("GetLastReplayBufferReplay").get(
                    "savedReplayPath", ""
                )
                call("SaveReplayBuffer")
                self.deadline = now + 15
            else:
                self.issue = "Метка сохранена. Включите буфер повтора в OBS."
        if self.deadline:
            path = call("GetLastReplayBufferReplay").get("savedReplayPath")
            if path and path != self.before and Path(path).is_file():
                self.file = path
                self.saved = self.mark
                self.deadline = 0
            elif now > self.deadline:
                self.issue = "OBS не подтвердил сохранение повтора."
                self.deadline = 0
        cue = plan.get("replay")
        if self.started:
            if program != REPLAY:
                self.started = 0
            else:
                status = call("GetMediaInputStatus", inputName=PLAYER)
                over = status.get("mediaState") in (
                    "OBS_MEDIA_STATE_ENDED",
                    "OBS_MEDIA_STATE_STOPPED",
                    "OBS_MEDIA_STATE_ERROR",
                )
                if (
                    now - self.started > 125
                    or (now - self.started > 1 and over)
                    or plan["scene"] != "game"
                ):
                    call("SetCurrentProgramScene", sceneName=scenes[plan["scene"]])
                    self.started = 0
                return True
        if (
            cue
            and cue["id"] != self.played
            and self.file
            and cue["clip"] == self.saved
            and program == scenes["game"]
            and plan["scene"] == "game"
        ):
            self.played = cue["id"]
            call(
                "SetInputSettings",
                inputName=PLAYER,
                inputSettings={
                    "local_file": self.file,
                    "is_local_file": True,
                    "looping": False,
                },
                overlay=True,
            )
            call("SetCurrentProgramScene", sceneName=REPLAY)
            self.started = now
            call(
                "TriggerMediaInputAction",
                inputName=PLAYER,
                mediaAction="OBS_WEBSOCKET_MEDIA_INPUT_ACTION_RESTART",
            )
            return True
        return False
