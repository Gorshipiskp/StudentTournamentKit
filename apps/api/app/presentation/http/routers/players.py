"""Player avatar: organizer upload + public GET (logo pattern)."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, File, HTTPException, UploadFile
from fastapi.responses import RedirectResponse, Response

from app.application.commands.manage_teams import (
    TeamError,
    clear_player_avatar,
    pull_steam_avatar,
    set_player_avatar,
)
from app.domain.tournament.player_avatar import resolve_avatar_serve
from app.infrastructure.persistence.unit_of_work import SqlAlchemyUnitOfWork
from app.presentation.http.deps.organizer_auth import RequireOrganizer

router = APIRouter(prefix="/api/v1/players", tags=["players"])


@router.post("/{player_id}/avatar")
async def post_avatar(
    player_id: str,
    _session: RequireOrganizer,
    avatar: UploadFile = File(...),
) -> dict[str, Any]:
    data = await avatar.read()
    try:
        with SqlAlchemyUnitOfWork() as uow:
            player = set_player_avatar(
                uow,
                player_id=player_id,
                data=data,
                content_type=avatar.content_type,
            )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except TeamError as exc:
        raise HTTPException(status_code=400, detail=exc.message) from exc
    return player.to_public_dict()


@router.delete("/{player_id}/avatar")
def delete_avatar(player_id: str, _session: RequireOrganizer) -> dict[str, Any]:
    try:
        with SqlAlchemyUnitOfWork() as uow:
            player = clear_player_avatar(uow, player_id=player_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return player.to_public_dict()


@router.post("/{player_id}/avatar/steam")
def post_avatar_steam(player_id: str, _session: RequireOrganizer) -> dict[str, Any]:
    try:
        with SqlAlchemyUnitOfWork() as uow:
            player = pull_steam_avatar(uow, player_id=player_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except TeamError as exc:
        raise HTTPException(status_code=400, detail=exc.message) from exc
    return player.to_public_dict()


@router.get("/{player_id}/avatar")
def get_avatar(player_id: str) -> Response:
    """Public file for admin preview / overlay (no organizer auth)."""
    with SqlAlchemyUnitOfWork() as uow:
        player = uow.players.get(player_id)
    if player is None:
        raise HTTPException(status_code=404, detail="player not found")
    served = resolve_avatar_serve(player)
    ver = player.avatar_version()
    if served.redirect_url:
        return RedirectResponse(url=served.redirect_url, status_code=302)
    return Response(
        content=served.body or b"",
        media_type=served.media_type or "image/svg+xml",
        headers={
            "Cache-Control": "public, max-age=300, must-revalidate",
            "ETag": f'"{ver}"',
        },
    )
