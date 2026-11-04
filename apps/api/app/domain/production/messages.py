"""Production WS / HTTP message shapes (no OBS SDK types)."""

from __future__ import annotations

from typing import Any

from app.domain.production.entities import ProductionSession

PROTOCOL_VERSION = 1

TYPE_AGENT_HELLO = "agent.hello"
TYPE_AGENT_PING = "agent.ping"
TYPE_AGENT_PONG = "agent.pong"
TYPE_PRODUCTION_DESIRED = "production.desired"
TYPE_PRODUCTION_ACTUAL = "production.actual"

ALLOWED_SCENES = frozenset(
    {"waiting", "intro", "teams", "ingame", "break", "winner"}
)
ALLOWED_STREAMS = frozenset({"off", "on"})


def clamp_overlay_delay_seconds(value: Any) -> float:
    try:
        n = float(value)
    except (TypeError, ValueError):
        return 0.0
    if n != n or n < 0:
        return 0.0
    return min(n, 8.0)


def desired_fields(
    session: ProductionSession, *, overlay_delay_seconds: float = 0.0
) -> dict[str, Any]:
    return {
        "scene": session.desired_scene,
        "stream": session.desired_stream,
        "overlay_delay_seconds": clamp_overlay_delay_seconds(overlay_delay_seconds),
    }


def desired_message(
    session: ProductionSession, *, overlay_delay_seconds: float = 0.0
) -> dict[str, Any]:
    return {
        "protocol": PROTOCOL_VERSION,
        "type": TYPE_PRODUCTION_DESIRED,
        "match_id": session.match_id,
        "desired": desired_fields(
            session, overlay_delay_seconds=overlay_delay_seconds
        ),
    }


def actual_ack_message(session: ProductionSession) -> dict[str, Any]:
    return {
        "protocol": PROTOCOL_VERSION,
        "type": "production.actual_ack",
        "match_id": session.match_id,
        "actual": {
            "scene": session.actual_scene,
            "stream": session.actual_stream,
        },
        "agent_status": session.agent_status,
        "obs_status": session.obs_status,
        "broadcast_status": session.broadcast_status,
    }
