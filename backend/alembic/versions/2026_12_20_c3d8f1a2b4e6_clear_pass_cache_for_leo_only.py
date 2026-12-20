"""clear the pass cache: passes are now predicted for LEO objects only (F16)

Revision ID: c3d8f1a2b4e6
Revises: a1c4e7d20b3f
Create Date: 2026-12-20 20:00:00.000000

"""

from collections.abc import Sequence

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "c3d8f1a2b4e6"
down_revision: str | Sequence[str] | None = "a1c4e7d20b3f"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Data only: the cache still holds MEO/GEO/HEO passes; every cell is recomputed on demand."""
    op.execute("DELETE FROM pass_predictions")


def downgrade() -> None:
    """Nothing to restore: the cache is rebuilt on the next request."""
