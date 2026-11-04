"""Match aggregate — lifecycle + game view (no MatchZy/RCON)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


from app.domain.match.series import extra_side_names
from app.domain.match.review import (
    REVIEW_NONE,
    REVIEW_PAUSE_PENDING,
    REVIEW_PAUSED,
    REVIEW_REQUESTED,
)


MATCH_SCHEDULED = "scheduled"
MATCH_SERVER_ASSIGNED = "server_assigned"
MATCH_WARMUP = "warmup"
MATCH_KNIFE = "knife"
MATCH_LIVE = "live"
MATCH_MAP_END = "map_end"
MATCH_COMPLETED = "completed"
MATCH_CANCELLED = "cancelled"
MATCH_FORFEITED = "forfeited"

# Матч, который должен быть на стенде (не черновик и не финал).
MATCH_ACTIVE_STATUSES = (
    MATCH_SERVER_ASSIGNED,
    MATCH_WARMUP,
    MATCH_KNIFE,
    MATCH_LIVE,
)


@dataclass
class Match:
    id: str
    tournament_id: str
    status: str = MATCH_SCHEDULED
    review_status: str = REVIEW_NONE
    review_resolution: str | None = None
    version: int = 1
    score_team_a: int = 0
    score_team_b: int = 0
    round_number: int = 0
    map_name: str | None = None
    phase: str = "warmup"
    game_server_id: str | None = None
    last_sequence: int = 0
    reconcile_needed: bool = False
    actual_paused: bool = False
    desired_paused: bool = False
    webhook_secret: str | None = None
    game_endpoint_url: str | None = None
    # Extra SteamID64 (spec/admin); survives bracket rebuild while this match row exists (F4).
    allowlist_extra: list[dict[str, str]] | None = None
    # Two team ids the director confirmed. Empty means the bracket pair is the door.
    door_teams: list[str] | None = None
    # Duel number the director picked, and the two player ids while the door is narrow.
    door_duel: int | None = None
    door_pair: list[str] | None = None
    # Steam IDs crossed off this match. They stay on the team and on the staff list.
    kicked_steam_ids: list[str] | None = None
    allowlist_status: dict[str, Any] | None = None
    # Last CS2/Fake pawn list (overlay cards). Empty = no strip.
    live_players: list[dict[str, Any]] | None = None
    # Duel series. Empty means an ordinary match: server rounds write the map score.
    series: dict[str, Any] | None = None

    def to_public_dict(self) -> dict[str, Any]:
        split_brain = self.desired_paused != self.actual_paused
        banner = None
        if self.review_status == REVIEW_REQUESTED:
            banner = "review_requested"
        elif self.review_status == REVIEW_PAUSE_PENDING:
            banner = "pause_pending"
        elif self.review_status == REVIEW_PAUSED:
            banner = "tech_pause"
        payload = {
            "id": self.id,
            "tournament_id": self.tournament_id,
            "status": self.status,
            "review_status": self.review_status,
            "review_resolution": self.review_resolution,
            "version": self.version,
            "score": {"team_a": self.score_team_a, "team_b": self.score_team_b},
            "round": self.round_number,
            "map": self.map_name,
            "phase": self.phase,
            "game_server_id": self.game_server_id,
            "game_endpoint_url": self.game_endpoint_url,
            "last_sequence": self.last_sequence,
            "reconcile_needed": self.reconcile_needed,
            "actual_paused": self.actual_paused,
            "desired_paused": self.desired_paused,
            "split_brain": split_brain,
            "judge_banner": banner,
        }
        if self.series:
            payload["series"] = self.series
            extras = extra_side_names(self.series, self.live_players)
            if extras:
                payload["extra_names"] = extras
        return payload


@dataclass(frozen=True)
class ApplyResult:
    applied: bool
    reason: str
    status_changed: bool = False
    score_changed: bool = False
    previous_status: str | None = None
    transitions: tuple[str, ...] = field(default_factory=tuple)
    duel_wrote: bool = False
    duel_pause: bool = False
    duel_spec: bool = False
