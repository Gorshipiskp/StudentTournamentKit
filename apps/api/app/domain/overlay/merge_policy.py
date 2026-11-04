"""Merge game view + production scene + overrides + judge → overlay data."""

from __future__ import annotations

from typing import Any

from app.domain.match.series import overlay_block
from app.domain.overlay.entities import (
    DEFAULT_TEAM_A_NAME,
    DEFAULT_TEAM_B_NAME,
    WATERMARK_TEXT,
)
from app.domain.overlay.player_cards import overlay_player_cards_block, resolve_player_cards_mode
from app.domain.overlay.live_fx import auto_mvp_enabled


def merge_overlay_data(
    *,
    match_public: dict[str, Any],
    desired_scene: str,
    manual_overrides: dict[str, Any] | None = None,
    branding: dict[str, Any] | None = None,
    tournament_name: str | None = None,
    live_fx: dict[str, Any] | None = None,
    live_action: dict[str, Any] | None = None,
    player_cards: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """
    Priority: judge_banner > manual_overrides > game_state (score/round/map).
    Scene always from production desired.
    Watermark always visible (no disable flag).
    Branding is additive (logo_url / colors) — never hides watermark.
    live_fx is ephemeral broadcast chrome (bomb / round win); optional.
    live_action is the kill ticker; optional and independent of live_fx.
    """
    overrides = dict(manual_overrides or {})
    score = match_public.get("score") or {}
    team_a_score = int(score.get("team_a", 0))
    team_b_score = int(score.get("team_b", 0))
    if "score_team_a" in overrides:
        team_a_score = int(overrides["score_team_a"])
    if "score_team_b" in overrides:
        team_b_score = int(overrides["score_team_b"])

    team_a_name = str(overrides.get("team_a_name") or DEFAULT_TEAM_A_NAME)
    team_b_name = str(overrides.get("team_b_name") or DEFAULT_TEAM_B_NAME)

    judge_status = str(match_public.get("review_status") or "none")
    banner = match_public.get("judge_banner")
    if "judge_banner" in overrides:
        banner = overrides["judge_banner"]

    map_name = match_public.get("map")
    if "map" in overrides:
        map_name = overrides["map"]

    round_number = int(match_public.get("round") or 0)
    if "round" in overrides:
        round_number = int(overrides["round"])

    data: dict[str, Any] = {
        "scene": desired_scene,
        "team_a": {"name": team_a_name, "score": team_a_score},
        "team_b": {"name": team_b_name, "score": team_b_score},
        "map": map_name,
        "round": round_number,
        "phase": match_public.get("phase"),
        "match_status": match_public.get("status"),
        "paused": bool(match_public.get("actual_paused")),
        "judge": {"status": judge_status, "banner": banner},
        "watermark": {"text": WATERMARK_TEXT, "visible": True},
        "auto_mvp": auto_mvp_enabled(overrides),
    }
    if tournament_name:
        data["tournament_name"] = tournament_name
    if branding:
        data["branding"] = branding
    if live_fx:
        data["fx"] = live_fx
    if live_action:
        data["action"] = live_action
    data["player_cards"] = overlay_player_cards_block(
        player_cards,
        resolve_player_cards_mode(overrides),
    )
    delay = _overlay_delay_seconds(overrides)
    if delay is not None:
        data["overlay_delay_seconds"] = delay
    raw_series = match_public.get("series")
    block = overlay_block(raw_series if isinstance(raw_series, dict) else None)
    if block:
        data["series"] = block
    return data


def resolved_overlay_delay_seconds(
    *,
    data: dict[str, Any] | None = None,
    overrides: dict[str, Any] | None = None,
) -> float:
    """Same number overlay snapshot uses (0–8). Missing → 0 (local, no SRT lag)."""
    if isinstance(data, dict) and "overlay_delay_seconds" in data:
        return _clamp_overlay_delay(data["overlay_delay_seconds"])
    n = _overlay_delay_seconds(overrides or {})
    return 0.0 if n is None else n


def _overlay_delay_seconds(overrides: dict[str, Any]) -> float | None:
    if "overlay_delay_seconds" not in overrides:
        return None
    return _clamp_overlay_delay(overrides["overlay_delay_seconds"])


def _clamp_overlay_delay(value: Any) -> float:
    try:
        n = float(value)
    except (TypeError, ValueError):
        return 0.0
    if n != n or n < 0:
        return 0.0
    return min(n, 8.0)
