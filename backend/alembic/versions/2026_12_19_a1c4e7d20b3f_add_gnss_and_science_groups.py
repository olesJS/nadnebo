"""add gnss and science satellite groups

Revision ID: a1c4e7d20b3f
Revises: 9b355d5b077d
Create Date: 2026-12-19 12:00:00.000000

"""

from collections.abc import Sequence

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "a1c4e7d20b3f"
down_revision: str | Sequence[str] | None = "9b355d5b077d"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Data only: the first import of these groups is made by the scheduler."""
    op.execute(
        """
        INSERT INTO satellite_groups (code, title, celestrak_group, refresh_hours, is_active)
        VALUES ('gnss', 'Навігаційні (GNSS)', 'gnss', 12, true),
               ('science', 'Наукові', 'science', 12, true)
        ON CONFLICT (code) DO NOTHING
        """
    )


def downgrade() -> None:
    op.execute("DELETE FROM satellite_groups WHERE code IN ('gnss', 'science')")
