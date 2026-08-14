"""Team and player commands."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import uuid4

from app.application.unit_of_work import UnitOfWork
from app.domain.tournament.steam_id import (
    MSG_VANITY,
    SteamIdParseError,
    parse_steam_id,
    vanity_slug,
)
from app.domain.tournament.team_entities import (
    AVATAR_MAX_BYTES,
    AVATAR_TYPES,
    MAX_NAME_LEN,
    MAX_NICKNAME_LEN,
    MAX_PLAYERS_PER_TEAM,
    MAX_TAG_LEN,
    MAX_TEAMS_PER_TOURNAMENT,
    Player,
    Team,
)
from app.infrastructure.steam_web_api import (
    MSG_NO_KEY,
    EnvSteamWebClient,
    SteamApiError,
    SteamWebClient,
)

MSG_STEAM_TAKEN = "Этот SteamID уже привязан к другому игроку в этом турнире."
MSG_AVATAR_TOO_LARGE = "Фото больше 2 МБ. Сожмите картинку и загрузите снова."
MSG_AVATAR_TYPE = "Нужен файл jpeg, png или webp."
MSG_AVATAR_EMPTY = "Файл пустой — выберите фото."
MSG_NO_STEAM_ID = "Сначала укажите SteamID."
MSG_NO_STEAM_AVATAR = "У этого профиля нет аватара в Steam."
MSG_VANITY_NOT_FOUND = "Такой профиль Steam не найден. Вставьте ID64 или другую ссылку."


class TeamError(Exception):
    def __init__(self, message: str, *, code: str = "invalid") -> None:
        super().__init__(message)
        self.message = message
        self.code = code


def _require_tournament(uow: UnitOfWork, tournament_id: str) -> None:
    if uow.tournaments.get(tournament_id) is None:
        raise KeyError(f"tournament not found: {tournament_id}")


def _require_team_in_tournament(uow: UnitOfWork, tournament_id: str, team_id: str) -> Team:
    team = uow.teams.get(team_id)
    if team is None or team.tournament_id != tournament_id:
        raise KeyError(f"team not found: {team_id}")
    return team


def _steam_client(steam: SteamWebClient | None) -> SteamWebClient:
    return steam if steam is not None else EnvSteamWebClient.from_env()


def _normalize_steam(
    raw: str | None,
    *,
    steam: SteamWebClient | None = None,
) -> str | None:
    slug = vanity_slug(raw)
    if slug:
        client = _steam_client(steam)
        if not client.has_key():
            raise TeamError(MSG_VANITY, code="steam_vanity")
        try:
            resolved = client.resolve_vanity(slug)
        except SteamApiError as exc:
            raise TeamError(exc.message, code=exc.code) from None
        if not resolved:
            raise TeamError(MSG_VANITY_NOT_FOUND, code="steam_vanity_not_found")
        try:
            return parse_steam_id(resolved)
        except SteamIdParseError as exc:
            raise TeamError(exc.message, code=exc.code) from exc
    try:
        return parse_steam_id(raw)
    except SteamIdParseError as exc:
        raise TeamError(exc.message, code=exc.code) from exc


def _try_fill_steam_avatar(player: Player, steam: SteamWebClient) -> None:
    """Best-effort cache. Never raises; never overwrites own photo blob (F3)."""
    if not player.steam_id or not steam.has_key():
        return
    try:
        url = steam.get_avatar_url(player.steam_id)
    except SteamApiError:
        return
    if not url:
        return
    player.steam_avatar_url = url
    player.steam_avatar_fetched_at = datetime.now(UTC)


def _assert_steam_unique(
    uow: UnitOfWork,
    tournament_id: str,
    steam_id: str,
    *,
    except_player_id: str | None = None,
) -> None:
    for team in uow.teams.list_for_tournament(tournament_id):
        for player in uow.players.list_for_team(team.id):
            if player.steam_id == steam_id and player.id != except_player_id:
                raise TeamError(MSG_STEAM_TAKEN, code="steam_taken")


def create_team(
    uow: UnitOfWork,
    *,
    tournament_id: str,
    name: str,
    tag: str = "",
) -> Team:
    _require_tournament(uow, tournament_id)
    clean_name = (name or "").strip()
    if not clean_name:
        raise TeamError("name required", code="name_required")
    if len(clean_name) > MAX_NAME_LEN:
        raise TeamError(f"name max {MAX_NAME_LEN} chars", code="name_too_long")
    clean_tag = (tag or "").strip()
    if len(clean_tag) > MAX_TAG_LEN:
        raise TeamError(f"tag max {MAX_TAG_LEN} chars", code="tag_too_long")
    if uow.teams.count_for_tournament(tournament_id) >= MAX_TEAMS_PER_TOURNAMENT:
        raise TeamError(
            f"max {MAX_TEAMS_PER_TOURNAMENT} teams per tournament",
            code="team_limit",
        )
    if uow.teams.find_by_name(tournament_id, clean_name) is not None:
        raise TeamError("team name already used in this tournament", code="name_taken")

    team = Team(
        id=str(uuid4()),
        tournament_id=tournament_id,
        name=clean_name,
        tag=clean_tag,
    )
    uow.teams.add(team)
    uow.commit()
    return team


def update_team(
    uow: UnitOfWork,
    *,
    tournament_id: str,
    team_id: str,
    name: str | None = None,
    tag: str | None = None,
) -> Team:
    team = _require_team_in_tournament(uow, tournament_id, team_id)
    if name is not None:
        clean_name = name.strip()
        if not clean_name:
            raise TeamError("name required", code="name_required")
        if len(clean_name) > MAX_NAME_LEN:
            raise TeamError(f"name max {MAX_NAME_LEN} chars", code="name_too_long")
        existing = uow.teams.find_by_name(tournament_id, clean_name)
        if existing is not None and existing.id != team.id:
            raise TeamError("team name already used in this tournament", code="name_taken")
        team.name = clean_name
    if tag is not None:
        clean_tag = tag.strip()
        if len(clean_tag) > MAX_TAG_LEN:
            raise TeamError(f"tag max {MAX_TAG_LEN} chars", code="tag_too_long")
        team.tag = clean_tag
    uow.teams.save(team)
    uow.commit()
    return team


def delete_team(uow: UnitOfWork, *, tournament_id: str, team_id: str) -> None:
    _require_team_in_tournament(uow, tournament_id, team_id)
    uow.players.delete_for_team(team_id)
    uow.teams.delete(team_id)
    uow.commit()


def create_player(
    uow: UnitOfWork,
    *,
    tournament_id: str,
    team_id: str,
    nickname: str,
    steam_id: str | None = None,
    is_coach: bool = False,
    steam: SteamWebClient | None = None,
) -> Player:
    _require_team_in_tournament(uow, tournament_id, team_id)
    clean_nick = (nickname or "").strip()
    if not clean_nick:
        raise TeamError("nickname required", code="nickname_required")
    if len(clean_nick) > MAX_NICKNAME_LEN:
        raise TeamError(f"nickname max {MAX_NICKNAME_LEN} chars", code="nickname_too_long")
    client = _steam_client(steam)
    clean_steam = _normalize_steam(steam_id, steam=client)
    if clean_steam:
        _assert_steam_unique(uow, tournament_id, clean_steam)
    if uow.players.count_for_team(team_id) >= MAX_PLAYERS_PER_TEAM:
        raise TeamError(
            f"max {MAX_PLAYERS_PER_TEAM} players per team",
            code="player_limit",
        )

    player = Player(
        id=str(uuid4()),
        team_id=team_id,
        nickname=clean_nick,
        steam_id=clean_steam,
        is_coach=bool(is_coach),
    )
    _try_fill_steam_avatar(player, client)
    uow.players.add(player)
    uow.commit()
    return player


def update_player(
    uow: UnitOfWork,
    *,
    tournament_id: str,
    team_id: str,
    player_id: str,
    nickname: str | None = None,
    steam_id: str | None = None,
    is_coach: bool | None = None,
    steam_id_provided: bool = False,
    steam: SteamWebClient | None = None,
) -> Player:
    _require_team_in_tournament(uow, tournament_id, team_id)
    player = uow.players.get(player_id)
    if player is None or player.team_id != team_id:
        raise KeyError(f"player not found: {player_id}")
    if nickname is not None:
        clean_nick = nickname.strip()
        if not clean_nick:
            raise TeamError("nickname required", code="nickname_required")
        if len(clean_nick) > MAX_NICKNAME_LEN:
            raise TeamError(f"nickname max {MAX_NICKNAME_LEN} chars", code="nickname_too_long")
        player.nickname = clean_nick
    if steam_id_provided or steam_id is not None:
        client = _steam_client(steam)
        clean_steam = _normalize_steam(steam_id, steam=client)
        if clean_steam:
            _assert_steam_unique(
                uow,
                tournament_id,
                clean_steam,
                except_player_id=player.id,
            )
        if clean_steam != player.steam_id:
            player.steam_avatar_url = None
            player.steam_avatar_fetched_at = None
        player.steam_id = clean_steam
        if clean_steam:
            _try_fill_steam_avatar(player, client)
    if is_coach is not None:
        player.is_coach = bool(is_coach)
    uow.players.save(player)
    uow.commit()
    return player


def delete_player(
    uow: UnitOfWork,
    *,
    tournament_id: str,
    team_id: str,
    player_id: str,
) -> None:
    _require_team_in_tournament(uow, tournament_id, team_id)
    player = uow.players.get(player_id)
    if player is None or player.team_id != team_id:
        raise KeyError(f"player not found: {player_id}")
    uow.players.delete(player_id)
    uow.commit()


def set_player_avatar(
    uow: UnitOfWork,
    *,
    player_id: str,
    data: bytes,
    content_type: str | None,
) -> Player:
    player = uow.players.get(player_id)
    if player is None:
        raise KeyError(f"player not found: {player_id}")
    if not data:
        raise TeamError(MSG_AVATAR_EMPTY, code="avatar_empty")
    if len(data) > AVATAR_MAX_BYTES:
        raise TeamError(MSG_AVATAR_TOO_LARGE, code="avatar_too_large")
    ctype = (content_type or "").split(";")[0].strip().lower()
    if ctype == "image/jpg":
        ctype = "image/jpeg"
    if ctype not in AVATAR_TYPES:
        raise TeamError(MSG_AVATAR_TYPE, code="avatar_bad_type")
    player.avatar_blob = data
    player.avatar_content_type = ctype
    uow.players.save(player)
    uow.commit()
    return player


def clear_player_avatar(uow: UnitOfWork, *, player_id: str) -> Player:
    player = uow.players.get(player_id)
    if player is None:
        raise KeyError(f"player not found: {player_id}")
    player.avatar_blob = None
    player.avatar_content_type = None
    uow.players.save(player)
    uow.commit()
    return player


def pull_steam_avatar(
    uow: UnitOfWork,
    *,
    player_id: str,
    steam: SteamWebClient | None = None,
) -> Player:
    player = uow.players.get(player_id)
    if player is None:
        raise KeyError(f"player not found: {player_id}")
    if not player.steam_id:
        raise TeamError(MSG_NO_STEAM_ID, code="steam_id_required")
    client = _steam_client(steam)
    if not client.has_key():
        raise TeamError(MSG_NO_KEY, code="steam_no_key")
    try:
        url = client.get_avatar_url(player.steam_id)
    except SteamApiError as exc:
        raise TeamError(exc.message, code=exc.code) from None
    if not url:
        raise TeamError(MSG_NO_STEAM_AVATAR, code="steam_no_avatar")
    player.steam_avatar_url = url
    player.steam_avatar_fetched_at = datetime.now(UTC)
    uow.players.save(player)
    uow.commit()
    return player
