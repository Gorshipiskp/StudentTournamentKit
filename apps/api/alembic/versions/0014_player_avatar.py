"""player avatar BLOB (TZ013 P2)

Revision ID: 0014_player_avatar
Revises: 0013_match_audit_log
Create Date: 2026-08-14
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import mysql

revision: str = "0014_player_avatar"
down_revision: str | None = "0013_match_audit_log"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "players",
        sa.Column("avatar_blob", mysql.MEDIUMBLOB(), nullable=True),
    )
    op.add_column(
        "players",
        sa.Column("avatar_content_type", sa.String(length=64), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("players", "avatar_content_type")
    op.drop_column("players", "avatar_blob")
