"""Какие части эфира задела отправка. Смена базы службу матча не включает."""

from __future__ import annotations


def _norm(path: str) -> str:
    return path.replace("\\", "/").lstrip("./")


def _ignored(path: str) -> bool:
    name = path.rsplit("/", 1)[-1]
    if name == ".env" or name.startswith(".env."):
        return True
    if "mediamtx" in path:
        return True
    if "MatchZy" in path or "matchzy" in path:
        return True
    return False


def _shared_pages(paths: list[str]) -> bool:
    """Общий код вкладок. Его правка должна попасть на все три страницы."""
    return any(p.startswith("packages/live-page/") or p.startswith("packages/ui-tokens/") for p in paths)


def classify(paths: list[str]) -> dict:
    norm = [_norm(p) for p in paths if p.strip()]
    schema = any(p.startswith("apps/api/alembic/versions/") and p.endswith(".py") for p in norm)
    api_code = any(
        p.startswith("apps/api/") and not p.startswith("apps/api/alembic/versions/") for p in norm
    )
    static: dict[str, bool] = {}
    if any(p.startswith("apps/overlay/") for p in norm) or _shared_pages(norm):
        static["overlay"] = True
        static["watch"] = True
    if any(p.startswith("apps/dashboard/") for p in norm) or _shared_pages(norm):
        static["director"] = True
    if any(p.startswith("apps/judge/") for p in norm) or _shared_pages(norm):
        static["judge"] = True
    bridge = any(
        p.startswith("infra/game-server/plugins/STK.Bridge/") and not p.endswith("config.json")
        for p in norm
    )
    out: dict = {
        "schema_blocked": schema,
        "ignored": [p for p in norm if _ignored(p)],
    }
    if schema or api_code:
        out["api"] = {"apply": not schema, "reason": "schema" if schema else ""}
    if static:
        out["static"] = static
    if any(p.startswith("apps/director-agent/") for p in norm):
        out["agent"] = {"apply": True}
    if bridge:
        out["bridge"] = {"apply": True}
    return out
