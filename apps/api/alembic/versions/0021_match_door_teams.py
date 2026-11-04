"""chosen teams for the server door

Revision ID: 0021_match_door_teams
Revises: 0020_outbox_attempts
Create Date: 2026-11-01
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import mysql

revision: str = "0021_match_door_teams"
down_revision: str | None = "0020_outbox_attempts"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "matches",
        sa.Column("door_teams_json", mysql.JSON(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("matches", "door_teams_json")
