"""last CS2/Fake pawn list on match (TZ015 P2)

Revision ID: 0018_match_live_players
Revises: 0017_match_allowlist_status
Create Date: 2026-08-14
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import mysql

revision: str = "0018_match_live_players"
down_revision: str | None = "0017_match_allowlist_status"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "matches",
        sa.Column(
            "live_players_json",
            mysql.JSON(),
            nullable=False,
            server_default=sa.text("(CAST('[]' AS JSON))"),
        ),
    )


def downgrade() -> None:
    op.drop_column("matches", "live_players_json")
