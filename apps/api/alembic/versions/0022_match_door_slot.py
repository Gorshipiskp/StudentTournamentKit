"""duel number and narrow pair on the server door

Revision ID: 0022_match_door_slot
Revises: 0021_match_door_teams
Create Date: 2026-11-01
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import mysql

revision: str = "0022_match_door_slot"
down_revision: str | None = "0021_match_door_teams"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "matches",
        sa.Column("door_slot_json", mysql.JSON(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("matches", "door_slot_json")
