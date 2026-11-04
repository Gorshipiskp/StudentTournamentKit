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


def test_junk_steam_not_sent_to_server() -> None:
    uow, mid = _match_with_roster()
    match = uow.matches.get(mid)
    assert match is not None
    match.allowlist_extra = [{"steam_id": "STEAM_0:1:1", "label": "мусор"}]
    uow.matches.save(match)
    ids = collect_allowlist_steam_ids(uow, match_id=mid)
    assert "STEAM_0:1:1" not in ids
    body = get_match_join_list(uow, match_id=mid)
    extras = [row for row in body["items"] if row["extra"]]
    assert extras[0]["allowed"] is False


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


ID64_COACH = "76561198000000003"
ID64_STAFF = "76561198000000004"
ID64_GAMMA = "76561198000000005"


def test_coach_is_listed_but_not_admitted() -> None:
    uow, mid = _match_with_roster()
    match = uow.matches.get(mid)
    assert match is not None
    playing = next(team for team in uow.teams.list_for_tournament(match.tournament_id) if team.name == "Alpha")
    create_player(
        uow,
        tournament_id=match.tournament_id,
        team_id=playing.id,
        nickname="coach",
        steam_id=ID64_COACH,
        is_coach=True,
    )
    body = get_match_join_list(uow, match_id=mid)
    coach = next(row for row in body["items"] if row["nickname"] == "coach")
    assert coach["allowed"] is False
    assert "персонал" in coach["reason"]
    assert ID64_COACH not in body["steam_ids"]
    assert body["door"]["source"] == "bracket"


def test_staff_is_always_on_the_list_and_is_not_sent_by_itself() -> None:
    from app.application.commands.get_match_join_list import add_tournament_staff
    from app.application.commands.update_tournament import update_tournament

    uow, mid = _match_with_roster()
    match = uow.matches.get(mid)
    assert match is not None
    body = add_tournament_staff(uow, match_id=mid, steam_raw=ID64_STAFF, label="админ")
    assert ID64_STAFF in body["steam_ids"]
    assert ID64_A in body["steam_ids"]
    assert body["server"]["kind"] == "none"
    update_tournament(
        uow,
        tournament_id=match.tournament_id,
        settings={"configured_broadcast_delay_seconds": 8},
    )
    again = get_match_join_list(uow, match_id=mid)
    assert ID64_STAFF in again["steam_ids"]
    public = uow.tournaments.get(match.tournament_id).to_public_dict()
    assert "staff" not in public["settings"]
    with pytest.raises(AllowlistError, match="уже"):
        add_tournament_staff(uow, match_id=mid, steam_raw=ID64_STAFF)


def test_chosen_teams_replace_the_bracket_and_an_empty_list_is_not_sent() -> None:
    from app.application.commands.get_match_join_list import choose_door_teams
    from app.infrastructure.adapters.cs2.command_client import CommandAck

    uow, mid = _match_with_roster()
    match = uow.matches.get(mid)
    assert match is not None
    gamma = create_team(uow, tournament_id=match.tournament_id, name="Gamma")
    beta = next(team for team in uow.teams.list_for_tournament(match.tournament_id) if team.name == "Beta")
    create_player(
        uow,
        tournament_id=match.tournament_id,
        team_id=beta.id,
        nickname="beta",
        steam_id="76561198000000006",
    )
    create_player(
        uow,
        tournament_id=match.tournament_id,
        team_id=gamma.id,
        nickname="gamma",
        steam_id=ID64_GAMMA,
    )
    calls: list[dict] = []

    class Rec:
        def send(self, **kwargs):  # type: ignore[no-untyped-def]
            calls.append(kwargs)
            return CommandAck(http_status=200, ack_status="confirmed", error=None, result={})

    match.game_endpoint_url = "http://127.0.0.1:27099"
    uow.matches.save(match)
    body = choose_door_teams(
        uow,
        match_id=mid,
        team_a_id=next(
            team.id
            for team in uow.teams.list_for_tournament(match.tournament_id)
            if team.name == "Alpha"
        ),
        team_b_id=gamma.id,
        transport=Rec(),
    )
    assert body["door"]["source"] == "chosen"
    assert ID64_GAMMA in body["steam_ids"]
    assert ID64_A in body["steam_ids"]
    assert "76561198000000006" not in body["steam_ids"]
    assert calls[0]["command_type"] == "SetPlayerAllowlist"
    assert ID64_GAMMA in calls[0]["payload"]["steam_ids"]
    beta_players = [
        row["steam_id"]
        for row in body["items"]
        if row["team_name"] == "Beta" and row["allowed"]
    ]
    assert beta_players == []

    with pytest.raises(AllowlistError, match="две разные"):
        choose_door_teams(uow, match_id=mid, team_a_id=gamma.id, team_b_id=gamma.id)
    bare = create_match(uow, tournament_id=match.tournament_id)
    sent: list[dict] = []

    class Spy:
        def send(self, **kwargs):  # type: ignore[no-untyped-def]
            sent.append(kwargs)
            return CommandAck(http_status=200, ack_status="confirmed", error=None, result={})

    with pytest.raises(AllowlistError, match="Некого"):
        apply_match_allowlist(uow, match_id=bare.id, transport=Spy())
    assert sent == []


def test_a_failed_send_keeps_the_chosen_teams() -> None:
    from app.application.commands.get_match_join_list import choose_door_teams
    from app.infrastructure.adapters.cs2.command_client import CommandAck

    uow, mid = _match_with_roster()
    match = uow.matches.get(mid)
    assert match is not None
    match.game_endpoint_url = "http://127.0.0.1:27099"
    match.series = {"phase": "map"}
    uow.matches.save(match)
    alpha = next(team for team in uow.teams.list_for_tournament(match.tournament_id) if team.name == "Alpha")
    beta = next(team for team in uow.teams.list_for_tournament(match.tournament_id) if team.name == "Beta")
    with pytest.raises(AllowlistError, match="идёт карта"):
        choose_door_teams(uow, match_id=mid, team_a_id=alpha.id, team_b_id=beta.id)
    assert chosen_safe(uow, mid) is None

    match.series = {"phase": "duel"}
    uow.matches.save(match)

    class Down:
        def send(self, **_kwargs):  # type: ignore[no-untyped-def]
            return CommandAck(http_status=None, ack_status="failed", error="connection refused", result=None)

    body = choose_door_teams(
        uow, match_id=mid, team_a_id=alpha.id, team_b_id=beta.id, transport=Down()
    )
    assert body["door"]["source"] == "chosen"
    assert body["server"]["kind"] == "error"
    assert body["door"]["team_ids"] == [alpha.id, beta.id]


def test_narrow_door_keeps_only_the_pair_staff_and_outside_guest() -> None:
    from app.application.commands.get_match_join_list import (
        add_tournament_staff,
        confirm_duel_pair,
        open_team_door,
        select_duel_number,
    )
    from app.infrastructure.adapters.cs2.command_client import CommandAck

    uow, mid = _match_with_roster()
    match = uow.matches.get(mid)
    assert match is not None
    beta = next(team for team in uow.teams.list_for_tournament(match.tournament_id) if team.name == "Beta")
    mate = create_player(
        uow,
        tournament_id=match.tournament_id,
        team_id=beta.id,
        nickname="beta",
        steam_id="76561198000000006",
    )
    outsider = "76561198000000007"
    add_allowlist_extra(uow, match_id=mid, steam_raw=outsider, label="гость")
    add_allowlist_extra(uow, match_id=mid, steam_raw="76561198000000006", label="свой")
    add_tournament_staff(uow, match_id=mid, steam_raw=ID64_STAFF, label="админ")
    with pytest.raises(AllowlistError, match="номер"):
        confirm_duel_pair(uow, match_id=mid, player_a_id="x", player_b_id="y")
    select_duel_number(uow, match_id=mid, duel=1)
    alpha_player = next(
        player
        for player in uow.players.list_for_team(
            next(team.id for team in uow.teams.list_for_tournament(match.tournament_id) if team.name == "Alpha")
        )
        if player.nickname == "linked"
    )
    match.game_endpoint_url = "http://127.0.0.1:27099"
    uow.matches.save(match)

    class Rec:
        def __init__(self) -> None:
            self.payloads: list[list[str]] = []

        def send(self, **kwargs):  # type: ignore[no-untyped-def]
            self.payloads.append(list(kwargs["payload"]["steam_ids"]))
            return CommandAck(http_status=200, ack_status="confirmed", error=None, result={})

    transport = Rec()
    body = confirm_duel_pair(
        uow,
        match_id=mid,
        player_a_id=alpha_player.id,
        player_b_id=mate.id,
        transport=transport,
    )
    assert body["door"]["narrow"] is True
    sent = set(transport.payloads[0])
    assert sent == {ID64_A, "76561198000000006", ID64_STAFF, outsider}
    with pytest.raises(AllowlistError, match="снимите пару"):
        from app.application.commands.get_match_join_list import choose_door_teams

        choose_door_teams(
            uow,
            match_id=mid,
            team_a_id=alpha_player.team_id,
            team_b_id=beta.id,
        )
    opened = open_team_door(uow, match_id=mid, transport=transport)
    assert opened["door"]["narrow"] is False
    assert ID64_A in opened["steam_ids"]
    assert "76561198000000006" in opened["steam_ids"]


def chosen_safe(uow: InMemoryUnitOfWork, match_id: str) -> list[str] | None:
    from app.application.commands.get_match_join_list import chosen_team_ids

    match = uow.matches.get(match_id)
    assert match is not None
    return chosen_team_ids(match)
