"""Живые действия приёмника. Тесты подменяют apply.Ops, сюда ходят только скрипты."""

from __future__ import annotations

import os
import shutil
import subprocess
import urllib.request
from pathlib import Path

from live_receive.apply import apply_role
from live_receive.files import checksum_ok, deploy_tree, safe_extract


class NotReady(Exception):
    """Файл ещё не доехал. Живой процесс не трогали, ту же сборку можно пробовать снова."""


def _download(url: str, token: str, dest: Path, expected: str) -> bool:
    from live_receive.__main__ import download

    try:
        download(url, token, dest)
    except (OSError, urllib.error.URLError, TimeoutError):
        return False
    if not checksum_ok(dest, expected):
        dest.unlink(missing_ok=True)
        return False
    return True


class HostOps:
    def __init__(self, manifest: dict, token: str) -> None:
        self.manifest = manifest
        self.token = token
        self.root = Path(os.environ.get("STK_ROOT", Path.cwd()))
        self.cache = Path(os.environ.get("STK_LOG_DIR", self.root / "logs")) / "live-cache"

    def _part_file(self, part: dict, name: str) -> Path | None:
        url = str(part.get("url") or "")
        digest = str(part.get("sha256") or "")
        if not url or not digest:
            return None
        dest = self.cache / name
        if dest.is_file() and checksum_ok(dest, digest):
            return dest
        if not _download(url, self.token, dest, digest):
            raise NotReady(name)
        return dest

    def deploy_static(self, part: dict) -> bool:
        archive = self._part_file(part, "static.zip")
        if archive is None:
            return False
        import zipfile

        html = Path(os.environ.get("STK_NGINX_HTML", self.root / "infra" / "platform" / "nginx" / "html"))
        staging = self.cache / "static"
        if staging.exists():
            shutil.rmtree(staging)
        try:
            with zipfile.ZipFile(archive) as zf:
                safe_extract(zf, staging)
        except (zipfile.BadZipFile, ValueError):
            return False
        ok = True
        mapping = {
            "overlay": html / "overlay",
            "watch": html / "overlay",
            "director": html / "director",
            "judge": html / "judge",
        }
        for key, dest in mapping.items():
            src = staging / key
            if key == "watch":
                continue
            if part.get(key) and src.is_dir():
                deploy_tree(src, dest)
            elif part.get(key):
                ok = False
        return ok

    def recreate_api(self, image: str) -> bool:
        if not image:
            return False
        script = self.root / "docs" / "launch" / "run" / "vps-a-obnovit-api.sh"
        if not script.is_file():
            return False
        env = os.environ.copy()
        env["STK_API_IMAGE"] = image
        proc = subprocess.run(["sh", str(script)], cwd=self.root, env=env, check=False)
        if proc.returncode == 75:
            raise NotReady("api")
        return proc.returncode == 0

    def ready_sha(self) -> str | None:
        base = os.environ.get("STK_PLATFORM_URL", "http://127.0.0.1:8000").rstrip("/")
        try:
            with urllib.request.urlopen(base + "/ready", timeout=5) as resp:
                import json

                data = json.loads(resp.read().decode("utf-8"))
        except (OSError, urllib.error.URLError, TimeoutError, ValueError):
            return None
        sha = data.get("build_sha") if isinstance(data, dict) else None
        return sha if isinstance(sha, str) and sha else None

    def swap_agent(self, part: dict) -> bool:
        archive = self._part_file(part, "agent.zip")
        if archive is None:
            return False
        import zipfile

        dest_dir = self.root / "apps" / "director-agent"
        try:
            with zipfile.ZipFile(archive) as zf:
                info = next((item for item in zf.infolist() if item.filename.replace("\\", "/") == "stk-director-agent.next.exe"), None)
                if info is None:
                    return False
                safe_extract(zf, dest_dir)
        except (zipfile.BadZipFile, ValueError):
            return False
        script = self.root / "docs" / "launch" / "run" / "07-obnovit-agenta.ps1"
        if not script.is_file():
            return False
        proc = subprocess.run(
            ["powershell", "-NoProfile", "-File", str(script), "-Unattended"],
            cwd=self.root,
            check=False,
        )
        if proc.returncode == 75:
            raise NotReady("agent")
        return proc.returncode == 0

    def overlay_scene(self) -> tuple[str, bool, bool]:
        return _agent_overlay_state()

    def refresh_overlay(self) -> str:
        return _agent_refresh()

    def match_window(self) -> tuple[str | None, bool]:
        return _match_window()

    def install_bridge(self, part: dict) -> str:
        archive = self._part_file(part, "bridge.zip")
        os.environ["STK_BRIDGE_ZIP"] = str(archive)
        return install_bridge_zip()


def _control_secret() -> str:
    path = Path(os.environ.get("STK_LOG_DIR", "logs")) / "director-agent.control"
    try:
        return path.read_text(encoding="utf-8").strip()
    except OSError:
        return ""


def _agent_call(method: str, path: str) -> dict | None:
    import json

    secret = _control_secret()
    if not secret:
        return None
    port = os.environ.get("STK_AGENT_CONTROL_PORT", "27110")
    url = f"http://127.0.0.1:{port}{path}"
    req = urllib.request.Request(
        url,
        method=method,
        headers={"X-STK-Control": secret},
    )
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            return json.loads(resp.read().decode("utf-8") or "{}")
    except urllib.error.HTTPError as exc:
        try:
            return json.loads(exc.read().decode("utf-8") or "{}")
        except (OSError, ValueError):
            return {"error": "http", "status": exc.code}
    except (OSError, urllib.error.URLError, TimeoutError, ValueError):
        return None


def _agent_overlay_state() -> tuple[str, bool, bool]:
    body = _agent_call("GET", "/v1/health") or {}
    return (
        str(body.get("scene") or ""),
        bool(body.get("cut_armed")),
        bool(body.get("tech_pause")),
    )


def _agent_refresh() -> str:
    body = _agent_call("POST", "/v1/overlay/refresh") or {}
    if body.get("status") == "refreshed":
        return "now"
    return "wait"


def _match_window() -> tuple[str | None, bool]:
    import json

    base = os.environ.get("STK_PLATFORM_URL", "").rstrip("/")
    match_id = os.environ.get("STK_MATCH_ID", "").strip()
    if not base or not match_id:
        return None, False
    url = f"{base}/api/v1/matches/{match_id}/overlay"
    try:
        with urllib.request.urlopen(url, timeout=5) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except (OSError, urllib.error.URLError, TimeoutError, ValueError):
        return None, False
    if not isinstance(data, dict):
        return None, False
    inner = data.get("data") if isinstance(data.get("data"), dict) else data
    phase = inner.get("phase")
    return (phase if isinstance(phase, str) else None), bool(inner.get("paused"))


def install_bridge_zip() -> str:
    import zipfile

    from live_receive.files import install_bridge, safe_extract
    from live_receive.rcon import exec_command

    archive = Path(os.environ.get("STK_BRIDGE_ZIP", ""))
    dest_raw = os.environ.get("STK_BRIDGE_DIR", "").strip()
    host = os.environ.get("CS2_RCON_HOST", "127.0.0.1")
    port = int(os.environ.get("CS2_RCON_PORT", "27015") or "27015")
    password = os.environ.get("CS2_RCON_PASSWORD", "")
    health_url = os.environ.get("STK_BRIDGE_HEALTH_URL", "http://127.0.0.1:27099/health")
    if not archive.is_file() or not dest_raw or not password:
        raise NotReady("bridge")
    dest = Path(dest_raw)
    staging = Path(os.environ.get("STK_LOG_DIR", "logs")) / "bridge-staging"
    if staging.exists():
        shutil.rmtree(staging)
    staging.mkdir(parents=True)
    try:
        with zipfile.ZipFile(archive) as zf:
            safe_extract(zf, staging)
    except (zipfile.BadZipFile, ValueError):
        return "rolled_back"

    def rcon(command: str) -> None:
        exec_command(host, port, password, command)

    def health() -> bool:
        import json

        try:
            with urllib.request.urlopen(health_url, timeout=3) as resp:
                if resp.status != 200:
                    return False
                body = json.loads(resp.read().decode("utf-8") or "{}")
        except (OSError, urllib.error.URLError, TimeoutError, ValueError):
            return False
        return isinstance(body, dict) and body.get("status") == "ok"

    return install_bridge(staging, dest, unload=lambda: rcon("css_plugins unload STK.Bridge"), load=lambda: rcon("css_plugins load STK.Bridge"), health=health)


def run_role(role: str, manifest: dict, state: dict | None, *, token: str) -> dict | None:
    sha = str(manifest.get("sha") or "")
    if not sha:
        return None
    return apply_role(role, manifest, state, HostOps(manifest, token))
