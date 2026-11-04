"""Один проход приёмника. Опасные действия приходят снаружи, чтобы их можно было подменить в тесте."""

from __future__ import annotations

from typing import Any, Protocol

from live_receive.decide import agent_may_swap, bridge_window, overlay_action


class Ops(Protocol):
    def deploy_static(self, part: dict[str, Any]) -> bool: ...

    def recreate_api(self, image: str) -> bool: ...

    def ready_sha(self) -> str | None: ...

    def swap_agent(self, part: dict[str, Any]) -> bool: ...

    def overlay_scene(self) -> tuple[str, bool, bool]: ...

    def refresh_overlay(self) -> str: ...

    def match_window(self) -> tuple[str | None, bool]: ...

    def install_bridge(self, part: dict[str, Any]) -> str: ...


def _base(sha: str, previous: dict[str, Any] | None) -> dict[str, Any]:
    if previous and previous.get("sha") == sha:
        return dict(previous)
    return {"sha": sha, "status": "pending"}


def apply_role(role: str, manifest: dict[str, Any], state: dict[str, Any] | None, ops: Ops) -> dict[str, Any]:
    sha = str(manifest.get("sha") or "")
    out = _base(sha, state)

    if role == "platform":
        static = manifest.get("static")
        if static and out.get("static") != "done":
            out["static"] = "done" if ops.deploy_static(static) else "failed"
        api = manifest.get("api")
        if api and out.get("api") not in {"done", "skipped_schema", "rolled_back"}:
            if api.get("apply"):
                out["api"] = "done" if ops.recreate_api(str(api.get("image") or "")) else "rolled_back"
            else:
                out["api"] = "skipped_schema"
        if out.get("api") == "rolled_back" or out.get("static") == "failed":
            out["status"] = "failed"
        else:
            out["status"] = "applied"
        return out

    if role == "laptop":
        api = manifest.get("api") or {}
        api_in = "api" in manifest
        if manifest.get("agent") and out.get("agent") != "done":
            if not agent_may_swap(
                api_in_manifest=api_in,
                api_apply=bool(api.get("apply")),
                ready_sha=ops.ready_sha(),
                manifest_sha=sha,
            ):
                out["agent"] = "waiting_api"
                out["status"] = "pending"
                return out
            out["agent"] = "done" if ops.swap_agent(manifest["agent"]) else "failed"
        if manifest.get("static") and out.get("overlay") != "done":
            scene, cut_armed, tech_pause = ops.overlay_scene()
            if overlay_action(scene=scene, cut_armed=cut_armed, tech_pause=tech_pause) == "now":
                out["overlay"] = "done" if ops.refresh_overlay() == "now" else "waiting_scene"
            else:
                out["overlay"] = "waiting_scene"
        if out.get("agent") == "failed":
            out["status"] = "failed"
        elif out.get("overlay") == "waiting_scene" or out.get("agent") == "waiting_api":
            out["status"] = "pending" if out.get("agent") == "waiting_api" else "applied"
        else:
            out["status"] = "applied"
        return out

    if role == "game":
        if not manifest.get("bridge"):
            out["status"] = "applied"
            return out
        if out.get("bridge") == "done":
            out["status"] = "applied"
            return out
        phase, paused = ops.match_window()
        if not bridge_window(phase=phase, paused=paused):
            out["bridge"] = "waiting_phase"
            out["status"] = "applied"
            return out
        result = ops.install_bridge(manifest["bridge"])
        if result == "still_loaded":
            out["bridge"] = "waiting_phase"
            out["status"] = "applied"
            return out
        out["bridge"] = "done" if result == "done" else "rolled_back"
        out["status"] = "applied" if result == "done" else "failed"
        return out

    out["status"] = "failed"
    out["detail"] = "unknown_role"
    return out
