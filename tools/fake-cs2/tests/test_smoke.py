"""Pytest smoke for Fake Game Server (self-check)."""

from __future__ import annotations

import json
import urllib.request

from fake_cs2 import PROTOCOL_VERSION
from fake_cs2.cli import cmd_self_test
from fake_cs2.config import FakeConfig
from fake_cs2.events import EventEmitter
from fake_cs2.hmac_util import sign_body
from fake_cs2.server import FakeHttpServer
from fake_cs2.state import MatchState


def test_cli_self_test_exits_zero() -> None:
    class Args:
        pass

    assert cmd_self_test(Args()) == 0


def test_event_url_and_hmac_headers_shape() -> None:
    config = FakeConfig(
        platform_url="http://127.0.0.1:8000",
        match_id="m1",
        server_id="s1",
        webhook_secret="secret",
        dry_run=True,
    )
    assert config.events_url == "http://127.0.0.1:8000/api/v1/internal/cs2/events"
    state = MatchState(match_id="m1", server_id="s1")
    state.apply_command(
        command_id="c1", command_type="LoadMatch", payload={"map": "de_mirage"}
    )
    emitter = EventEmitter(config, state)
    event = emitter.build_event("round_start", {"round": 1, "phase": "buy"})
    raw = json.dumps(event, separators=(",", ":")).encode()
    sig = sign_body("secret", raw)
    assert sig.startswith("sha256=")
    assert len(sig) == len("sha256=") + 64


def test_pause_resume_forfeit_and_snapshot_http() -> None:
    config = FakeConfig(
        platform_url="http://127.0.0.1:8000",
        match_id="m_http",
        server_id="s_http",
        webhook_secret="sec",
        listen_host="127.0.0.1",
        listen_port=27197,
        dry_run=True,
    )
    state = MatchState(match_id=config.match_id, server_id=config.server_id)
    emitter = EventEmitter(config, state)
    server = FakeHttpServer(config, state, emitter)
    server.start(background=True)
    try:
        base = f"http://{config.listen_host}:{config.listen_port}"

        def post_cmd(payload: dict) -> dict:
            raw = json.dumps(payload).encode()
            req = urllib.request.Request(
                f"{base}/v1/commands",
                data=raw,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=2) as resp:
                return json.loads(resp.read().decode())

        assert post_cmd(
            {
                "command_id": "1",
                "type": "LoadMatch",
                "match_id": config.match_id,
                "payload": {"map": "de_nuke"},
            }
        )["status"] == "confirmed"
        assert post_cmd({"command_id": "2", "type": "PauseMatch"})["status"] == "confirmed"
        assert state.paused
        assert post_cmd({"command_id": "3", "type": "ResumeMatch"})["status"] == "confirmed"
        snap = post_cmd({"command_id": "4", "type": "GetSnapshot"})
        assert snap["status"] == "confirmed"
        assert snap["result"]["snapshot"]["map"] == "de_nuke"
        ff = post_cmd(
            {
                "command_id": "5",
                "type": "ForfeitMatch",
                "payload": {"losing_team": "team_a"},
            }
        )
        assert ff["status"] == "confirmed"
        assert state.completed

        with urllib.request.urlopen(f"{base}/health", timeout=2) as resp:
            health = json.loads(resp.read().decode())
        assert health["protocol_version"] == PROTOCOL_VERSION
    finally:
        server.stop()


def test_load_match_fills_mock_players() -> None:
    state = MatchState(match_id="m_p", server_id="s_p")
    assert state.snapshot()["players"] == []
    ack = state.apply_command(
        command_id="l1", command_type="LoadMatch", payload={"map": "de_mirage"}
    )
    assert ack.status == "confirmed"
    players = state.snapshot()["players"]
    assert len(players) == 10
    assert {p["side"] for p in players} == {"team_a", "team_b"}
    first = players[0]
    for key in (
        "steam_id",
        "name",
        "side",
        "hp",
        "armor",
        "helmet",
        "money",
        "weapon",
        "nades",
        "alive",
    ):
        assert key in first


def test_set_player_allowlist_ack_and_snapshot() -> None:
    state = MatchState(match_id="m_al", server_id="s_al")
    ack = state.apply_command(
        command_id="al1",
        command_type="SetPlayerAllowlist",
        payload={"steam_ids": ["76561198000000000", "76561198000000001", "76561198000000000"]},
    )
    assert ack.status == "confirmed"
    assert ack.result is not None
    assert ack.result["count"] == 2
    assert ack.result["steam_ids"] == ["76561198000000000", "76561198000000001"]
    assert state.snapshot()["allowlist"]["steam_ids"] == [
        "76561198000000000",
        "76561198000000001",
    ]

    empty = state.apply_command(
        command_id="al2",
        command_type="SetPlayerAllowlist",
        payload={"steam_ids": []},
    )
    assert empty.status == "confirmed"
    assert state.snapshot()["allowlist"]["steam_ids"] == []

    bad = state.apply_command(
        command_id="al3",
        command_type="SetPlayerAllowlist",
        payload={},
    )
    assert bad.status == "failed"


def test_end_round_includes_mvp_after_load_match() -> None:
    state = MatchState(match_id="m_mvp", server_id="s_mvp")
    state.apply_command(
        command_id="load", command_type="LoadMatch", payload={"map": "de_mirage"}
    )
    end = state.end_round(winner="team_a")
    assert end["winner"] == "team_a"
    assert end["mvp"]["name"]
    assert end["mvp"]["steam_id"]
    assert end["mvp"]["reason"]


def test_workshop_load_remembers_the_number_and_keeps_the_label() -> None:
    state = MatchState(match_id="m_shop", server_id="s_shop")
    record = state.apply_command(
        command_id="shop",
        command_type="LoadMatch",
        payload={"map": "aim_redline", "workshop_id": "3070293282"},
    )
    loaded = record.result or {}
    assert loaded["map"] == "aim_redline"
    assert loaded["workshop_id"] == "3070293282"
    assert state.snapshot()["map"] == "aim_redline"
    assert state.snapshot()["workshop_id"] == "3070293282"
    assert state.paused is False
    held = state.apply_command(
        command_id="shop-hold",
        command_type="LoadMatch",
        payload={"map": "aim_redline", "workshop_id": "3070293282", "hold": True},
    )
    assert (held.result or {})["map"] == "aim_redline"
    assert state.paused is True


def test_end_round_without_roster_omits_mvp() -> None:
    state = MatchState(match_id="m_no_mvp", server_id="s_no")
    state.apply_command(
        command_id="load", command_type="LoadMatch", payload={"map": "de_mirage"}
    )
    state.players = []
    end = state.end_round(winner="team_b")
    assert end["winner"] == "team_b"
    assert "mvp" not in end
