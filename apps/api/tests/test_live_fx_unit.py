"""Unit tests for overlay live FX builders."""

from __future__ import annotations

from app.domain.overlay.live_fx import (
    attach_mvp_fields,
    build_live_fx,
    prepare_round_win_mvp,
    strip_mvp_fields,
)
from app.domain.overlay.merge_policy import merge_overlay_data


def test_bomb_planted_fx_has_timer():
    fx = build_live_fx("bomb_planted", {"site": 1, "timer_sec": 40}, sequence=5)
    assert fx is not None
    assert fx["kind"] == "bomb_planted"
    assert fx["timer_sec"] == 40
    assert fx["site"] == 1
    assert fx["seq"] == 5


def test_defuse_start_maps_to_bomb_defusing():
    fx = build_live_fx("bomb_defuse_start", {"has_kit": True}, sequence=6)
    assert fx is not None
    assert fx["kind"] == "bomb_defusing"
    assert fx["has_kit"] is True


def test_round_end_maps_to_round_win_side():
    fx = build_live_fx("round_end", {"winner": "team_a"}, sequence=7)
    assert fx is not None
    assert fx["kind"] == "round_win"
    assert fx["side"] == "team_a"


def test_merge_includes_fx():
    data = merge_overlay_data(
        match_public={
            "score": {"team_a": 1, "team_b": 0},
            "round": 2,
            "status": "live",
            "phase": "live",
            "actual_paused": False,
            "review_status": "none",
            "judge_banner": None,
            "map": "de_mirage",
        },
        desired_scene="ingame",
        live_fx={"kind": "bomb_planted", "label": "Бомба заложена", "ttl_ms": 1000, "seq": 1, "at": "t"},
    )
    assert data["fx"]["kind"] == "bomb_planted"
    assert data["auto_mvp"] is True


def test_round_end_without_mvp_has_no_mvp_fields():
    fx = build_live_fx("round_end", {"winner": "team_a"}, sequence=7)
    assert fx is not None
    assert fx["kind"] == "round_win"
    assert "mvp_name" not in fx
    prepared = prepare_round_win_mvp(fx, {}, auto_mvp=True)
    assert prepared is not None
    assert prepared["kind"] == "round_win"
    assert "mvp_name" not in prepared


def test_attach_mvp_keeps_round_win_kind_and_seq():
    fx = build_live_fx("round_end", {"winner": "team_b"}, sequence=11)
    assert fx is not None
    out = attach_mvp_fields(fx, {"name": "Frost", "reason": "лучший в раунде", "steam_id": "1"})
    assert out["kind"] == "round_win"
    assert out["seq"] == 11
    assert out["label"] == "Победа T"
    assert out["mvp_name"] == "Frost"
    assert out["mvp_reason"] == "лучший в раунде"


def test_auto_mvp_off_strips_without_clearing_win():
    fx = build_live_fx("round_end", {"winner": "team_a"}, sequence=3)
    assert fx is not None
    out = prepare_round_win_mvp(
        fx, {"mvp": {"name": "Frost", "reason": "лучший в раунде"}}, auto_mvp=False
    )
    assert out is not None
    assert out["kind"] == "round_win"
    assert "mvp_name" not in out


def test_strip_mvp_fields_leaves_kind():
    fx = {
        "kind": "round_win",
        "label": "Победа CT",
        "seq": 4,
        "mvp_name": "Frost",
        "mvp_reason": "лучший в раунде",
        "mvp_avatar_url": None,
        "mvp_steam_id": "1",
    }
    out = strip_mvp_fields(fx)
    assert out is not None
    assert out["kind"] == "round_win"
    assert out["label"] == "Победа CT"
    assert out["seq"] == 4
    assert "mvp_name" not in out
    assert "mvp_reason" not in out
