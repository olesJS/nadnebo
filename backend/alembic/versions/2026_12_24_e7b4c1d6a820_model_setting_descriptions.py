"""describe the model settings in Ukrainian

Revision ID: e7b4c1d6a820
Revises: d5e2a9c7f310
Create Date: 2026-12-24 21:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "e7b4c1d6a820"
down_revision: str | Sequence[str] | None = "d5e2a9c7f310"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

NEW = {
    "k_h": "Вага високих хмар",
    "k_m": "Вплив Місяця",
    "k_l": "Дільник рівня засвічення (шкала Бортля)",
    "t_ref_hours": "Тривалість темряви для повної оцінки, год",
}
OLD = {
    "k_h": "F13: weight of high clouds in C_eff",
    "k_m": "F13: Moon penalty coefficient",
    "k_l": "F13: light pollution (Bortle) divisor",
    "t_ref_hours": "F13: reference dark time T_ref, h",
}


def _describe(descriptions: dict[str, str]) -> None:
    settings = sa.table(
        "model_settings", sa.column("key", sa.String), sa.column("description", sa.String)
    )
    for key, text in descriptions.items():
        op.execute(settings.update().where(settings.c.key == key).values(description=text))


def upgrade() -> None:
    _describe(NEW)


def downgrade() -> None:
    _describe(OLD)
