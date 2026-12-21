"""Build the Studio plugin without distributing local config, logs or credentials."""

import subprocess
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

root = Path(__file__).resolve().parents[1]
src = root / "infra/game-server/plugins/STK.Bridge"
subprocess.run(
    ["dotnet", "build", str(src), "-c", "Release", "--nologo", "-v", "minimal"],
    check=True,
)
out = root / "artifacts/studio/STK.Bridge-0.6.0.zip"
out.parent.mkdir(parents=True, exist_ok=True)
build = src / "bin/Release/net8.0"
items = [
    build / name
    for name in (
        "STK.Bridge.dll",
        "STK.Bridge.deps.json",
        "STK.Bridge.runtimeconfig.json",
    )
]
items.extend([src / "STUDIO.md", src / "config.studio.example.json"])
with ZipFile(out, "w", compression=ZIP_DEFLATED) as z:
    for item in items:
        z.write(item, "STK.Bridge/" + item.name)
    for name in ("start-stk-bots.cmd", "stk-bots.py"):
        z.write(root / "infra/game-server" / name, "server-root/" + name)
with ZipFile(out) as z:
    if z.testzip() is not None:
        raise RuntimeError("Bad plugin archive")
print(out)
