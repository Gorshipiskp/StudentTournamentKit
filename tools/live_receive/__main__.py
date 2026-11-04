"""Приём текущей сборки ветки live. Пустой ключ — приём молчит."""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

from live_receive.files import checksum_ok
from live_receive.manifest import classify
from live_receive.state import acquire_lock, needs_work, read_state, release_lock, write_state


def fetch_bytes(url: str, token: str, accept: str, timeout: float = 15) -> bytes:
    req = urllib.request.Request(
        url,
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": accept,
            "User-Agent": "stk-live-receive",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def fetch_json(url: str, token: str, timeout: float = 15) -> dict:
    data = json.loads(fetch_bytes(url, token, "application/vnd.github+json", timeout).decode("utf-8"))
    if not isinstance(data, dict):
        raise ValueError("manifest is not an object")
    return data


def fetch_manifest_file(url: str, token: str, timeout: float = 15) -> dict:
    """Файл сборки, а не описание файла. Иначе приёмник вечно видит пустую сборку."""
    data = json.loads(fetch_bytes(url, token, "application/octet-stream", timeout).decode("utf-8"))
    if not isinstance(data, dict):
        raise ValueError("manifest is not an object")
    return data


def manifest_from_release(release: dict) -> dict | None:
    """Берёт live-manifest.json из списка файлов выпуска."""
    for asset in release.get("assets") or []:
        if not isinstance(asset, dict):
            continue
        if asset.get("name") != "live-manifest.json":
            continue
        return asset
    return None


def download(url: str, token: str, dest: Path, timeout: float = 60) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(
        url,
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/octet-stream",
            "User-Agent": "stk-live-receive",
        },
    )
    tmp = dest.with_suffix(dest.suffix + ".part")
    with urllib.request.urlopen(req, timeout=timeout) as resp, tmp.open("wb") as handle:
        while True:
            chunk = resp.read(1024 * 1024)
            if not chunk:
                break
            handle.write(chunk)
    os_replace(tmp, dest)


def os_replace(src: Path, dest: Path) -> None:
    import os

    os.replace(src, dest)


def poll_once(*, repo: str, token: str, role: str, state_path: Path, lock_path: Path) -> str:
    url = f"https://api.github.com/repos/{repo}/releases/tags/live"
    try:
        release = fetch_json(url, token)
    except (urllib.error.URLError, TimeoutError, ValueError, json.JSONDecodeError):
        return "idle"
    asset = manifest_from_release(release)
    if asset is None:
        return "idle"
    manifest_url = str(asset.get("url") or "")
    if not manifest_url:
        return "idle"
    try:
        manifest = fetch_manifest_file(manifest_url, token)
    except (urllib.error.URLError, TimeoutError, ValueError, json.JSONDecodeError):
        return "idle"
    sha = str(manifest.get("sha") or "")
    if not sha:
        return "idle"
    state = read_state(state_path)
    if not needs_work(state, sha, role):
        return "same"
    if not acquire_lock(lock_path):
        return "locked"
    try:
        from live_receive.runner import NotReady, run_role

        new_state = run_role(role, manifest, state, token=token)
        if new_state is not None:
            write_state(state_path, new_state)
            return str(new_state.get("status") or "applied")
        return "idle"
    except NotReady:
        return "retry"
    finally:
        release_lock(lock_path)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="live_receive")
    sub = parser.add_subparsers(dest="cmd", required=True)

    classify_p = sub.add_parser("classify")
    classify_p.add_argument("files", nargs="*", help="paths, or empty to read stdin")

    check_p = sub.add_parser("checksum")
    check_p.add_argument("path")
    check_p.add_argument("expected")

    run_p = sub.add_parser("run")
    run_p.add_argument("--role", required=True, choices=("laptop", "platform", "game"))
    run_p.add_argument("--once", action="store_true")

    sub.add_parser("bridge-install")

    args = parser.parse_args(argv)
    if args.cmd == "classify":
        files = list(args.files)
        if not files:
            files = [line.strip() for line in sys.stdin if line.strip()]
        json.dump(classify(files), sys.stdout, ensure_ascii=False)
        sys.stdout.write("\n")
        return 0
    if args.cmd == "checksum":
        return 0 if checksum_ok(Path(args.path), args.expected) else 1
    if args.cmd == "bridge-install":
        from live_receive.runner import install_bridge_zip

        return 0 if install_bridge_zip() == "done" else 1
    token = os.environ.get("STK_LIVE_READ_TOKEN", "").strip()
    repo = os.environ.get("STK_LIVE_REPO", "").strip()
    if not token or not repo or "/" not in repo:
        print("live receive idle: STK_LIVE_READ_TOKEN or STK_LIVE_REPO is empty")
        return 0
    log_dir = Path(os.environ.get("STK_LOG_DIR", "logs"))
    state_path = log_dir / f"live-applied-{args.role}.json"
    lock_path = log_dir / "patch.lock"
    while True:
        try:
            poll_once(repo=repo, token=token, role=args.role, state_path=state_path, lock_path=lock_path)
        except Exception as exc:
            print(f"live receive error: {type(exc).__name__}")
        if args.once:
            return 0
        time.sleep(15)


if __name__ == "__main__":
    raise SystemExit(main())
