"""One disposable Studio, the C# listener and webhook sender, and an in-memory game console."""

import os
import secrets
import socket
import subprocess
import tempfile
import threading
import time
from pathlib import Path

import httpx
import uvicorn

from apps.studio.main import create_app


def wait_for(check, seconds=12):
    until = time.monotonic() + seconds
    while time.monotonic() < until:
        if check():
            return
        time.sleep(0.1)
    raise RuntimeError("Timed out waiting for the local bridge.")


def exercise(client, port, bridge_port):
    client.headers["Authorization"] = (
        "Bearer "
        + client.post("/session", json={"password": os.environ["STUDIO_PASSWORD"]})
        .raise_for_status()
        .json()["token"]
    )
    cup = (
        client.post(
            "/cups",
            json={"name": "Test", "count": 2, "size": 1, "format": "bo1", "live": True},
        )
        .raise_for_status()
        .json()["id"]
    )
    path = "/cups/" + cup

    def read():
        return client.get(path).raise_for_status().json()["cup"]

    def match():
        return read()["matches"][0]

    def act(action, **data):
        response = client.post(
            path + "/action",
            json={
                "key": secrets.token_hex(16),
                "version": read()["version"],
                "action": action,
                **data,
            },
        )
        if not response.is_success:
            raise RuntimeError(response.json().get("detail"))

    for i in range(2):
        act(
            "team",
            index=i,
            name="team" + str(i),
            players=[{"nick": "player" + str(i), "steam": str(76561198000000000 + i)}],
        )
    act("seed")
    dll = Path(
        "infra/game-server/plugins/STK.Bridge.Loop/bin/Debug/net8.0/STK.Bridge.Loop.dll"
    )
    process = subprocess.Popen(
        ["dotnet", str(dll), str(port), str(bridge_port), match()["id"]]
    )
    try:
        wait_for(lambda: match().get("plugin") == "loop")
        act("admit", staff=[])
        wait_for(lambda: not match()["blocks"])
        act("start")
        act("review")
        act("pause")
        wait_for(lambda: match()["review"] == "paused")
        act("resume")
        wait_for(lambda: match()["review"] == "none" and match()["score"] == [1, 0])
        if process.wait(timeout=4) != 0:
            raise RuntimeError("C# harness failed")
        act("result")
        if read()["champion"] != 0:
            raise RuntimeError("Incorrect champion")
        print("PASS | signed C# heartbeat, roster, pause, resume, round, champion")
    finally:
        if process.poll() is None:
            process.terminate()
            process.wait(timeout=4)


def main():
    subprocess.run(
        [
            "dotnet",
            "build",
            "infra/game-server/plugins/STK.Bridge.Loop",
            "--nologo",
            "-v",
            "quiet",
        ],
        check=True,
    )
    with tempfile.TemporaryDirectory() as folder, socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
        with socket.socket() as bridge:
            bridge.bind(("127.0.0.1", 0))
            bridge_port = bridge.getsockname()[1]
        os.environ.update(
            STUDIO_PASSWORD=secrets.token_urlsafe(24),
            STUDIO_BRIDGE_SECRET=secrets.token_hex(32),
            STUDIO_BRIDGE_URL="http://127.0.0.1:" + str(bridge_port),
            STUDIO_SERVER_ID="studio-test",
            STUDIO_WHEP_URL="",
        )
        app = create_app(
            folder, db_url="sqlite:///" + (Path(folder) / "test.db").as_posix()
        )
        server = uvicorn.Server(
            uvicorn.Config(app, access_log=False, log_level="error")
        )
        thread = threading.Thread(
            target=server.run, kwargs={"sockets": [sock]}, daemon=True
        )
        thread.start()
        try:
            wait_for(lambda: server.started)
            with httpx.Client(
                base_url="http://127.0.0.1:" + str(port), trust_env=False
            ) as client:
                exercise(client, port, bridge_port)
        finally:
            server.should_exit = True
            thread.join(6)


if __name__ == "__main__":
    main()
