"""TZ015 P2: stitch CS2 pawns to Platform nick/avatar; snapshot players persist."""

from __future__ import annotations

from uuid import uuid4

from app.application.commands.create_match import create_match
from app.application.commands.game_server_registry import create_game_server
from app.application.commands.ingest_cs2_event import ingest_cs2_event
from app.application.commands.rebuild_overlay import (
    apply_overlay_override,
    get_overlay_message,
    rebuild_overlay_snapshot,
)
from app.domain.match.entities import Match
from app.domain.match.live_players import apply_live_players
from app.domain.match.reconcile import apply_snapshot_to_match
from app.domain.overlay.player_cards import player_cards_visible, stitch_player_cards
from app.domain.tournament.team_entities import Player, Team
from tests.fakes import InMemoryUnitOfWork

SID = "76561198000000001"
STRANGER = "76561198000000099"


def _pawn(
    steam_id: str | None,
    name: str,
    side: str = "team_a",
    money: int = 4300,
) -> dict:
    return {
        "steam_id": steam_id,
        "name": name,
        "side": side,
        "hp": 100,
        "armor": 100,
        "helmet": True,
        "money": money,
        "weapon": "m4a1",
        "nades": ["he", "flash"],
        "alive": True,
    }


def test_stitch_uses_platform_nick_and_avatar_url() -> None:
    frost = Player(id="p1", team_id="t1", nickname="Frost", steam_id=SID)
    by_steam = {SID: frost}
    cards = stitch_player_cards(
        [_pawn(SID, "game_nick", money=3550), _pawn(STRANGER, "Ash", side="team_b")],
        by_steam,
    )
    assert cards is not None
    assert cards["team_a"][0]["nickname"] == "Frost"
    assert cards["team_a"][0]["avatar_url"] == frost.to_public_dict()["avatar_url"]
    assert cards["team_a"][0]["money"] == 3550
    assert cards["team_b"][0]["nickname"] == "Ash"
    assert cards["team_b"][0]["avatar_url"] is None


def test_stitch_empty_roster_omits_cards() -> None:
    assert stitch_player_cards([], {}) is None
    assert stitch_player_cards(None, {}) is None


def test_apply_snapshot_stores_players() -> None:
    match = Match(id="m1", tournament_id="t1")
    changed = apply_snapshot_to_match(
        match,
        {
            "score": {"team_a": 1, "team_b": 0},
            "phase": "buy",
            "round": 3,
            "players": [_pawn(SID, "alpha1")],
        },
    )
    assert "players" in changed
    assert match.live_players is not None
    assert match.live_players[0]["name"] == "alpha1"
    assert match.live_players[0]["money"] == 4300


def test_overlay_rebuild_stitches_platform_player() -> None:
    uow = InMemoryUnitOfWork()
    match = create_match(uow, match_id="m_cards", webhook_secret="s")
    uow.teams.add(Team(id="t_alpha", tournament_id=match.tournament_id, name="Alpha"))
    uow.players.add(Player(id="p_frost", team_id="t_alpha", nickname="Frost", steam_id=SID))
    match.live_players = [_pawn(SID, "in_game"), _pawn(STRANGER, "Ash", side="team_b")]
    uow.matches.save(match)
    msg = rebuild_overlay_snapshot(uow, match, notify=False)
    cards = msg["data"]["player_cards"]
    assert cards["team_a"][0]["nickname"] == "Frost"
    assert cards["team_a"][0]["avatar_url"].startswith("/api/v1/players/p_frost/avatar")
    assert cards["team_b"][0]["nickname"] == "Ash"
    assert cards["team_b"][0]["avatar_url"] is None
    assert cards["mode"] == "auto"


def test_player_cards_visible_f4_f5() -> None:
    assert player_cards_visible("hidden", "buy") is False
    assert player_cards_visible("always", "live") is True
    assert player_cards_visible("auto", "buy") is True
    assert player_cards_visible("auto", "freeze") is True
    assert player_cards_visible("auto", "live") is False


def test_override_player_cards_mode() -> None:
    uow = InMemoryUnitOfWork()
    match = create_match(uow, match_id="m_mode", webhook_secret="s")
    match.live_players = [_pawn(SID, "alpha1")]
    uow.matches.save(match)
    hidden = apply_overlay_override(
        uow, match_id="m_mode", patch={"player_cards_mode": "hidden"}
    )
    assert hidden["data"]["player_cards"]["mode"] == "hidden"
    assert hidden["data"]["player_cards"]["team_a"][0]["nickname"] == "alpha1"
    always = apply_overlay_override(
        uow, match_id="m_mode", patch={"player_cards_mode": "always"}
    )
    assert always["data"]["player_cards"]["mode"] == "always"
    cleared = apply_overlay_override(uow, match_id="m_mode", clear=True)
    assert cleared["data"]["player_cards"]["mode"] == "auto"


def test_heartbeat_players_refresh_overlay_money() -> None:
    uow = InMemoryUnitOfWork()
    create_game_server(uow, server_id="srv_hb2", endpoint_url="http://x")
    match = create_match(
        uow,
        match_id="m_hb2",
        game_server_id="srv_hb2",
        game_endpoint_url="http://x",
        webhook_secret="s",
    )
    ingest_cs2_event(
        uow,
        event_id=str(uuid4()),
        sequence=1,
        server_id="srv_hb2",
        match_id="m_hb2",
        event_type="heartbeat",
        payload={
            "bridge_version": "0.3.5",
            "protocol_version": "1",
            "players": [_pawn(SID, "alpha1", money=2700)],
        },
    )
    stored = uow.matches.get(match.id)
    assert stored is not None
    assert apply_live_players(stored, stored.live_players) is False
    overlay = get_overlay_message(uow, match.id)
    assert overlay is not None
    assert overlay["data"]["player_cards"]["team_a"][0]["money"] == 2700
    assert overlay["data"]["player_cards"]["team_a"][0]["nickname"] == "alpha1"


def test_heartbeat_buy_updates_weapon_and_money() -> None:
    uow = InMemoryUnitOfWork()
    create_game_server(uow, server_id="srv_buy", endpoint_url="http://x")
    match = create_match(
        uow,
        match_id="m_buy",
        game_server_id="srv_buy",
        game_endpoint_url="http://x",
        webhook_secret="s",
    )
    pawn = _pawn(SID, "Ash", side="team_b", money=4750)
    pawn["weapon"] = "glock"
    pawn["nades"] = ["he", "smoke"]
    ingest_cs2_event(
        uow,
        event_id=str(uuid4()),
        sequence=1,
        server_id="srv_buy",
        match_id="m_buy",
        event_type="heartbeat",
        payload={"bridge_version": "0.3.9", "protocol_version": "1", "players": [pawn]},
    )
    v1 = get_overlay_message(uow, match.id)["version"]
    bought = {**pawn, "money": 2050, "weapon": "ak47", "nades": ["he", "smoke", "flash"]}
    ingest_cs2_event(
        uow,
        event_id=str(uuid4()),
        sequence=2,
        server_id="srv_buy",
        match_id="m_buy",
        event_type="heartbeat",
        payload={"bridge_version": "0.3.9", "protocol_version": "1", "players": [bought]},
    )
    overlay = get_overlay_message(uow, match.id)
    card = overlay["data"]["player_cards"]["team_b"][0]
    assert overlay["version"] == v1 + 1
    assert card["money"] == 2050
    assert card["weapon"] == "ak47"
    assert "flash" in card["nades"]

    ingest_cs2_event(
        uow,
        event_id=str(uuid4()),
        sequence=3,
        server_id="srv_buy",
        match_id="m_buy",
        event_type="heartbeat",
        payload={"bridge_version": "0.3.9", "protocol_version": "1", "players": [bought]},
    )
    assert get_overlay_message(uow, match.id)["version"] == overlay["version"]


def test_apply_live_players_detects_loadout_change() -> None:
    match = Match(id="m1", tournament_id="t1")
    first = _pawn(SID, "Ash", side="team_b", money=4750)
    first["weapon"] = "glock"
    assert apply_live_players(match, [first]) is True
    assert apply_live_players(match, [first]) is False
    bought = {**first, "money": 2050, "weapon": "ak47"}
    assert apply_live_players(match, [bought]) is True
    assert match.live_players[0]["weapon"] == "ak47"
    assert match.live_players[0]["money"] == 2050
