"""Unit: apply_overlay_fx for lab / manual FX inject."""

from __future__ import annotations

from app.application.commands.apply_overlay_fx import apply_overlay_fx
from app.application.commands.create_match import create_match
from app.application.commands.create_tournament_draft import create_tournament_draft
from tests.fakes import InMemoryUnitOfWork


def test_apply_overlay_fx_round_win() -> None:
    uow = InMemoryUnitOfWork()
    tid = create_tournament_draft(uow, name="Lab")["tournament_id"]
    match = create_match(uow, tournament_id=tid, match_id="m_fx_lab")
    msg = apply_overlay_fx(
        uow,
        match_id=match.id,
        kind="round_win",
        side="team_a",
        round_number=5,
    )
    assert msg["data"]["fx"]["kind"] == "round_win"
    assert msg["data"]["fx"]["side"] == "team_a"
    assert msg["data"]["fx"]["label"] == "Победа CT"


def test_apply_overlay_fx_clear() -> None:
    uow = InMemoryUnitOfWork()
    tid = create_tournament_draft(uow, name="Lab")["tournament_id"]
    match = create_match(uow, tournament_id=tid, match_id="m_fx_clear")
    apply_overlay_fx(uow, match_id=match.id, kind="bomb_planted", site=1)
    msg = apply_overlay_fx(uow, match_id=match.id, clear=True)
    assert msg["data"].get("fx") in (None, {})


def test_apply_overlay_fx_round_win_with_mvp() -> None:
    uow = InMemoryUnitOfWork()
    tid = create_tournament_draft(uow, name="Lab")["tournament_id"]
    match = create_match(uow, tournament_id=tid, match_id="m_fx_mvp")
    msg = apply_overlay_fx(
        uow,
        match_id=match.id,
        kind="round_win",
        side="team_a",
        round_number=5,
        mvp_name="Frost",
        mvp_reason="Лучший в раунде",
    )
    fx = msg["data"]["fx"]
    assert fx["kind"] == "round_win"
    assert fx["label"] == "Победа CT"
    assert fx["mvp_name"] == "Frost"
    assert fx["mvp_reason"] == "Лучший в раунде"


def test_apply_overlay_fx_kill_keeps_bomb() -> None:
    uow = InMemoryUnitOfWork()
    tid = create_tournament_draft(uow, name="Lab")["tournament_id"]
    match = create_match(uow, tournament_id=tid, match_id="m_fx_kill")
    apply_overlay_fx(uow, match_id=match.id, kind="bomb_planted", site=1)
    msg = apply_overlay_fx(
        uow,
        match_id=match.id,
        kind="kill",
        attacker_name="Frost",
        victim_name="Ash",
        weapon="ak47",
        headshot=True,
        side="team_a",
    )
    assert msg["data"]["fx"]["kind"] == "bomb_planted"
    action = msg["data"]["action"]
    assert action["kind"] == "kill"
    assert action["attacker_name"] == "Frost"
    assert action["victim_name"] == "Ash"
    assert action["headshot"] is True


def test_apply_overlay_fx_unknown_kind() -> None:
    uow = InMemoryUnitOfWork()
    tid = create_tournament_draft(uow, name="Lab")["tournament_id"]
    match = create_match(uow, tournament_id=tid, match_id="m_fx_bad")
    try:
        apply_overlay_fx(uow, match_id=match.id, kind="nope")
        raise AssertionError("expected ValueError")
    except ValueError as exc:
        assert "unknown fx kind" in str(exc)
