"""feature six well-known satellites, also when they are imported later

Revision ID: d5e2a9c7f310
Revises: c3d8f1a2b4e6
Create Date: 2026-12-20 22:00:00.000000

ISS, Tianhe, HST, Terra, Envisat and Ajisai are flagged `is_featured` (labelled on the globe,
"лише обрані"). Rows already in the catalog are updated here; rows CelesTrak adds later get the
flag from a BEFORE INSERT trigger. The importer's upsert never writes `is_featured`, so a later
import keeps the flag, and an admin who clears it keeps it cleared (the trigger fires on new rows
only; an upsert of an existing row takes the ON CONFLICT DO UPDATE path, which leaves it alone).
"""

from collections.abc import Sequence

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "d5e2a9c7f310"
down_revision: str | Sequence[str] | None = "c3d8f1a2b4e6"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# ISS (ZARYA), CSS (TIANHE), HST, TERRA, ENVISAT, AJISAI (EGS)
FEATURED = (25544, 48274, 20580, 25994, 27386, 16908)
IDS = ", ".join(map(str, FEATURED))


def upgrade() -> None:
    op.execute(f"UPDATE satellites SET is_featured = true WHERE norad_id IN ({IDS})")
    op.execute(
        """
        CREATE FUNCTION feature_default_satellites() RETURNS trigger
        LANGUAGE plpgsql AS $$
        BEGIN
            NEW.is_featured := true;
            RETURN NEW;
        END
        $$
        """
    )
    op.execute(
        f"""
        CREATE TRIGGER satellites_feature_defaults
        BEFORE INSERT ON satellites
        FOR EACH ROW WHEN (NEW.norad_id IN ({IDS}))
        EXECUTE FUNCTION feature_default_satellites()
        """
    )


def downgrade() -> None:
    op.execute("DROP TRIGGER satellites_feature_defaults ON satellites")
    op.execute("DROP FUNCTION feature_default_satellites()")
    op.execute(f"UPDATE satellites SET is_featured = false WHERE norad_id IN ({IDS})")
