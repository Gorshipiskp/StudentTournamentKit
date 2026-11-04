"""Копирование страниц и файлов моста. Старые куски с хэшем не удаляются."""

from __future__ import annotations

import hashlib
import os
import shutil
from pathlib import Path

SHELL_NAMES = {"index.html", "version.json"}
BRIDGE_KEEP = {"config.json", "sequence.txt", "allowlist.json", "command-acks.json"}
BRIDGE_COPY = {"STK.Bridge.dll", "STK.Bridge.deps.json", "STK.Bridge.pdb"}


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def checksum_ok(path: Path, expected: str) -> bool:
    wanted = (expected or "").strip().lower()
    if not wanted or not path.is_file():
        return False
    return sha256_file(path) == wanted


def _is_shell(relative: str) -> bool:
    name = relative.replace("\\", "/").rsplit("/", 1)[-1]
    return name in SHELL_NAMES or name.endswith(".html")


def deploy_order(relative_paths: list[str]) -> list[str]:
    assets = [p for p in relative_paths if not _is_shell(p)]
    shells = [p for p in relative_paths if _is_shell(p)]
    html = [p for p in shells if not p.replace("\\", "/").endswith("version.json")]
    versions = [p for p in shells if p.replace("\\", "/").endswith("version.json")]
    return assets + html + versions


def deploy_tree(src: Path, dest: Path) -> list[str]:
    """Кладёт файлы в dest. Уже лежащие чужие файлы не стирает."""
    files: list[str] = []
    for path in src.rglob("*"):
        if path.is_file():
            files.append(path.relative_to(src).as_posix())
    ordered = deploy_order(files)
    for relative in ordered:
        target = dest / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src / relative, target)
    return ordered


def bridge_names_to_copy(names: list[str]) -> list[str]:
    out: list[str] = []
    for name in names:
        base = name.replace("\\", "/").rsplit("/", 1)[-1]
        if base in BRIDGE_KEEP:
            continue
        if base in BRIDGE_COPY:
            out.append(base)
    return out


def safe_extract(archive, dest: Path) -> None:
    """Распаковка без выхода из папки назначения."""
    root = dest.resolve()
    root.mkdir(parents=True, exist_ok=True)
    for info in archive.infolist():
        name = info.filename.replace("\\", "/")
        if name.startswith("/") or name.startswith("../") or "/../" in f"/{name}/":
            raise ValueError("unsafe zip entry")
        target = (root / name).resolve()
        if target != root and root not in target.parents:
            raise ValueError("unsafe zip entry")
    archive.extractall(root)


def install_bridge(
    src: Path,
    dest: Path,
    *,
    unload,
    load,
    health,
) -> str:
    """Сначала выгрузка, потом подмена. Конфиг и состояние не трогает.

    Пока плагин не выгружен, текущий файл на месте. health() ложь —
    на место возвращается STK.Bridge.dll.prev.
    """
    names = bridge_names_to_copy([p.name for p in src.iterdir() if p.is_file()])
    if "STK.Bridge.dll" not in names:
        return "missing_dll"
    dest.mkdir(parents=True, exist_ok=True)
    current = dest / "STK.Bridge.dll"
    previous = dest / "STK.Bridge.dll.prev"
    staged = dest / "STK.Bridge.dll.incoming"
    shutil.copy2(src / "STK.Bridge.dll", staged)
    if staged.stat().st_size <= 0:
        staged.unlink(missing_ok=True)
        return "empty_dll"
    try:
        unload()
    except Exception:
        staged.unlink(missing_ok=True)
        raise
    if health():
        staged.unlink(missing_ok=True)
        return "still_loaded"
    if current.is_file():
        os.replace(current, previous)
    try:
        for name in names:
            if name == "STK.Bridge.dll":
                os.replace(staged, current)
            else:
                shutil.copy2(src / name, dest / name)
        load()
        if health():
            return "done"
    except Exception:
        pass
    if previous.is_file():
        try:
            unload()
        except Exception:
            pass
        os.replace(previous, current)
        try:
            load()
        except Exception:
            pass
    else:
        try:
            unload()
        except Exception:
            pass
    return "rolled_back"
