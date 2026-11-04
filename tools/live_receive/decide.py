"""Решения приёмника. Сеть и процессы сюда не входят."""

from __future__ import annotations

SAFE_OVERLAY_SCENES = frozenset({"waiting", "intro", "teams", "break", "winner"})
BRIDGE_PHASES = frozenset({"warmup", "freeze", "ended"})


def overlay_action(*, scene: str, cut_armed: bool, tech_pause: bool) -> str:
    """now — обновить табло. wait — оставить кадр как есть."""
    if cut_armed:
        return "wait"
    if tech_pause or (scene or "") in SAFE_OVERLAY_SCENES:
        return "now"
    return "wait"


def bridge_window(*, phase: str | None, paused: bool) -> bool:
    if paused:
        return True
    return (phase or "") in BRIDGE_PHASES


def page_may_reload(*, text_focused: bool, action_busy: bool) -> bool:
    return not text_focused and not action_busy


def watch_may_reload(*, phase: str | None, paused: bool, media_reconnecting: bool) -> bool:
    if media_reconnecting:
        return True
    return bridge_window(phase=phase, paused=paused)


def agent_may_swap(
    *,
    api_in_manifest: bool,
    api_apply: bool,
    ready_sha: str | None,
    manifest_sha: str,
) -> bool:
    """Агент меняется сразу, если служба в этой отправке не перезапускается."""
    if not api_in_manifest or not api_apply:
        return True
    return bool(ready_sha) and ready_sha == manifest_sha
