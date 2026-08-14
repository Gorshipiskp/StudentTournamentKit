"""Unit: match join list from bracket teams + SteamID."""

from __future__ import annotations

import pytest

from app.application.commands.create_match import create_match
from app.application.commands.create_tournament_draft import create_tournament_draft
from app.application.commands.get_match_join_list import (
    AllowlistError,
    add_allowlist_extra,
    apply_match_allowlist,
    collect_allowlist_steam_ids,
    get_match_join_list,
)
from app.application.commands.manage_bracket import assign_bracket_slot, generate_bracket, get_bracket_tree
from app.application.commands.manage_teams import create_player, create_team
from tests.fakes import InMemoryUnitOfWork

ID64_A = "76561198000000000"
ID64_SPEC = "76561198000000002"


def test_join_list_marks_steam_and_missing() -> None:
    uow = InMemoryUnitOfWork()
    tid = create_tournament_draft(uow, name="Cup")["tournament_id"]
    alpha = create_team(uow, tournament_id=tid, name="Alpha")
    beta = create_team(uow, tournament_id=tid, name="Beta")
    create_player(
        uow,
        tournament_id=tid,
        team_id=alpha.id,
        nickname="linked",
        steam_id=ID64_A,
    )
    create_player(uow, tournament_id=tid, team_id=beta.id, nickname="draft")
    generate_bracket(uow, tournament_id=tid, size=4)
    sf = [n for n in get_bracket_tree(uow, tournament_id=tid) if n.round == 0]
    assign_bracket_slot(
        uow,
        tournament_id=tid,
        node_id=sf[0].id,
        team_a_id=alpha.id,
        team_b_id=beta.id,
    )
    node = [n for n in get_bracket_tree(uow, tournament_id=tid) if n.id == sf[0].id][0]
    assert node.match_id

    body = get_match_join_list(uow, match_id=node.match_id)
    by_nick = {row["nickname"]: row for row in body["items"]}
    assert by_nick["linked"]["allowed"] is True
    assert by_nick["linked"]["steam_id"] == ID64_A
    assert by_nick["draft"]["allowed"] is False
    assert by_nick["draft"]["reason"] == "нет Steam — не пустим"
    assert body["steam_ids"] == [ID64_A]
    assert body["server"]["kind"] == "none"


def test_join_list_empty_without_bracket_teams() -> None:
    uow = InMemoryUnitOfWork()
    tid = create_tournament_draft(uow, name="Cup")["tournament_id"]
    match = create_match(uow, tournament_id=tid)
    body = get_match_join_list(uow, match_id=match.id)
    assert body["items"] == []
    assert body["steam_ids"] == []


def test_join_list_unknown_match() -> None:
    uow = InMemoryUnitOfWork()
    with pytest.raises(KeyError, match="match not found"):
        get_match_join_list(uow, match_id="nope")


def _match_with_roster() -> tuple:
    uow = InMemoryUnitOfWork()
    tid = create_tournament_draft(uow, name="Cup")["tournament_id"]
    alpha = create_team(uow, tournament_id=tid, name="Alpha")
    beta = create_team(uow, tournament_id=tid, name="Beta")
    create_player(
        uow,
        tournament_id=tid,
        team_id=alpha.id,
        nickname="linked",
        steam_id=ID64_A,
    )
    create_player(uow, tournament_id=tid, team_id=beta.id, nickname="draft")
    generate_bracket(uow, tournament_id=tid, size=4)
    sf = [n for n in get_bracket_tree(uow, tournament_id=tid) if n.round == 0]
    assign_bracket_slot(
        uow,
        tournament_id=tid,
        node_id=sf[0].id,
        team_a_id=alpha.id,
        team_b_id=beta.id,
    )
    node = [n for n in get_bracket_tree(uow, tournament_id=tid) if n.id == sf[0].id][0]
    assert node.match_id
    return uow, node.match_id


def test_extra_spec_in_payload_player_without_steam_omitted() -> None:
    uow, mid = _match_with_roster()
    add_allowlist_extra(
        uow,
        match_id=mid,
        steam_raw=f"https://steamcommunity.com/profiles/{ID64_SPEC}/",
        label="коммент",
    )
    ids = collect_allowlist_steam_ids(uow, match_id=mid)
    assert ID64_A in ids
    assert ID64_SPEC in ids
    assert ids == [ID64_A, ID64_SPEC]
    body = get_match_join_list(uow, match_id=mid)
    extras = [row for row in body["items"] if row["extra"]]
    assert extras[0]["nickname"] == "коммент"
    assert extras[0]["allowed"] is True


def test_add_extra_rejects_empty_and_duplicate() -> None:
    uow, mid = _match_with_roster()
    with pytest.raises(AllowlistError, match="SteamID"):
        add_allowlist_extra(uow, match_id=mid, steam_raw="")
    add_allowlist_extra(uow, match_id=mid, steam_raw=ID64_SPEC)
    with pytest.raises(AllowlistError, match="уже"):
        add_allowlist_extra(uow, match_id=mid, steam_raw=ID64_SPEC)


def test_apply_sends_set_player_allowlist() -> None:
    from app.infrastructure.adapters.cs2.command_client import CommandAck

    uow, mid = _match_with_roster()
    add_allowlist_extra(uow, match_id=mid, steam_raw=ID64_SPEC)
    match = uow.matches.get(mid)
    assert match is not None
    match.game_endpoint_url = "http://127.0.0.1:27099"
    uow.matches.save(match)

    calls: list[dict] = []

    class Rec:
        def send(self, **kwargs):  # type: ignore[no-untyped-def]
            calls.append(kwargs)
            return CommandAck(http_status=200, ack_status="confirmed", error=None, result={})

    body = apply_match_allowlist(uow, match_id=mid, transport=Rec())
    assert calls[0]["command_type"] == "SetPlayerAllowlist"
    assert calls[0]["payload"]["steam_ids"] == [ID64_A, ID64_SPEC]
    assert body["ack_status"] == "confirmed"
    assert body["server"]["kind"] == "ok"
    assert "челове" in body["server"]["text"]
    listed = get_match_join_list(uow, match_id=mid)
    assert listed["server"]["kind"] == "ok"


def test_apply_failed_ack_is_server_error() -> None:
    from app.infrastructure.adapters.cs2.command_client import CommandAck

    uow, mid = _match_with_roster()
    match = uow.matches.get(mid)
    assert match is not None
    match.game_endpoint_url = "http://127.0.0.1:27099"
    uow.matches.save(match)

    class Down:
        def send(self, **_kwargs):  # type: ignore[no-untyped-def]
            return CommandAck(
                http_status=None, ack_status="failed", error="connection refused", result=None
            )

    body = apply_match_allowlist(uow, match_id=mid, transport=Down())
    assert body["server"]["kind"] == "error"
    assert body["server"]["text"] == "Сервер не отвечает"


def test_empty_roster_warns_before_live() -> None:
    uow = InMemoryUnitOfWork()
    tid = create_tournament_draft(uow, name="Cup")["tournament_id"]
    match = create_match(uow, tournament_id=tid)
    body = get_match_join_list(uow, match_id=match.id)
    assert body["empty_live_warning"] is True
    assert body["server"]["kind"] == "none"


def test_allowlist_path_has_no_raw_rcon() -> None:
    import inspect

    from app.application.commands import get_match_join_list as join_mod
    from app.application.commands import start_match as start_mod

    for src in (inspect.getsource(join_mod), inspect.getsource(start_mod)):
        lower = src.lower()
        assert "rcon_password" not in lower
        assert "rcon_address" not in lower
        assert "SetPlayerAllowlist" in src or "TYPE_ALLOWLIST" in src
