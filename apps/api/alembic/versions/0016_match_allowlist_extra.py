"""match extras for spec/admin SteamIDs (TZ014 P3)

Revision ID: 0016_match_allowlist_extra
Revises: 0015_player_steam_avatar
Create Date: 2026-08-14
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import mysql

revision: str = "0016_match_allowlist_extra"
down_revision: str | None = "0015_player_steam_avatar"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "matches",
        sa.Column(
            "allowlist_extra_json",
            mysql.JSON(),
            nullable=False,
            server_default=sa.text("(CAST('[]' AS JSON))"),
        ),
    )


def downgrade() -> None:
    op.drop_column("matches", "allowlist_extra_json")
