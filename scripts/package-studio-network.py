"""Windows kit for the control room, game server, camera and OBS stations. No local settings."""

from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

root = Path(__file__).resolve().parents[1]
src = root / "apps/studio"
dest = root / "artifacts/studio/STK-Network.zip"
dest.parent.mkdir(exist_ok=True, parents=True)
files = [
    root / f"STK {role}.cmd"
    for role in ("Network", "Station", "OBS", "Highlights", "Studio")
]
files += [
    root / name
    for name in (
        "Start-Studio.ps1",
        "infra/game-server/stk-bots.py",
        "infra/game-server/start-stk-bots.cmd",
        "docs/studio/network.md",
        "docs/studio/network-report.html",
        "docs/studio/ux-audit.html",
    )
]
files += list((root / "docs/studio/network-shots").glob("*.png"))
files += list((root / "docs/studio/audit-shots").glob("*.png"))
files += list(src.glob("*.py")) + list(src.glob("requirements*.txt"))
files += [
    f
    for f in (src / "web").rglob("*")
    if f.suffix in (".html", ".css", ".js", ".woff2", ".txt", ".png")
]
with ZipFile(dest, "w", compression=ZIP_DEFLATED) as out:
    out.writestr(
        "START.txt",
        (
            "STK Studio   /   Генеральная репетиция\r\n\r\n"
            "Распакуйте архив целиком. Откройте docs/studio/network-report.html.\r\n"
            "Обзор новых экранов и архива карт в docs/studio/ux-audit.html.\r\n"
            "На основном ПК запустите STK Network.cmd. Нужен Python 3.11 или 3.12.\r\n"
            "При первом запуске требуется интернет для установки зависимостей.\r\n"
            "На ноутбуках откройте приглашения в браузере.\r\n"
            "Подробная инструкция находится в docs/studio/network.md.\r\n"
        ).encode("utf-8-sig"),
    )
    for f in files:
        out.write(f, f.relative_to(root).as_posix())
    out.write(root / "artifacts/studio/STK.Bridge-0.6.0.zip", "STK.Bridge-0.6.0.zip")
with ZipFile(dest) as out:
    if out.testzip():
        raise RuntimeError("Archive verification failed")
print(dest)
