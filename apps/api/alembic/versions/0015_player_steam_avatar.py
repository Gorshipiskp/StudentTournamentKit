"""player steam avatar cache (TZ013 P3)

Revision ID: 0015_player_steam_avatar
Revises: 0014_player_avatar
Create Date: 2026-08-14
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0015_player_steam_avatar"
down_revision: str | None = "0014_player_avatar"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "players",
        sa.Column("steam_avatar_url", sa.String(length=512), nullable=True),
    )
    op.add_column(
        "players",
        sa.Column("steam_avatar_fetched_at", sa.DateTime(timezone=True), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("players", "steam_avatar_fetched_at")
    op.drop_column("players", "steam_avatar_url")
