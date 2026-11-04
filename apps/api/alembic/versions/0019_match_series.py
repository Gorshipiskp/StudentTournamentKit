"""duel series JSON on match

Revision ID: 0019_match_series
Revises: 0018_match_live_players
Create Date: 2026-10-31
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import mysql

revision: str = "0019_match_series"
down_revision: str | None = "0018_match_live_players"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("matches", sa.Column("series_json", mysql.JSON(), nullable=True))


def downgrade() -> None:
    op.drop_column("matches", "series_json")
