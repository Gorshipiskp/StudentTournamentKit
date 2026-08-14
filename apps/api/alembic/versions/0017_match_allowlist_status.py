"""last allowlist apply status on match (TZ014 P4)

Revision ID: 0017_match_allowlist_status
Revises: 0016_match_allowlist_extra
Create Date: 2026-08-14
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import mysql

revision: str = "0017_match_allowlist_status"
down_revision: str | None = "0016_match_allowlist_extra"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "matches",
        sa.Column("allowlist_status_json", mysql.JSON(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("matches", "allowlist_status_json")
