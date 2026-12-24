from datetime import datetime
from decimal import Decimal

from sqlalchemy import BigInteger, ForeignKey, Numeric, SmallInteger, text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, id_pk
from app.models.enums import ImportStatus, pg_enum


class WeatherForecast(Base):
    __tablename__ = "weather_forecasts"

    grid_cell: Mapped[str] = mapped_column(primary_key=True)
    forecast_at: Mapped[datetime] = mapped_column(primary_key=True)
    cloud_total: Mapped[int | None] = mapped_column(SmallInteger)
    cloud_low: Mapped[int | None] = mapped_column(SmallInteger)
    cloud_mid: Mapped[int | None] = mapped_column(SmallInteger)
    cloud_high: Mapped[int | None] = mapped_column(SmallInteger)
    fetched_at: Mapped[datetime] = mapped_column(server_default=text("now()"))


class ModelSetting(Base):
    """Tunable model coefficients, e.g. night index k_h, k_m, k_l, T_ref."""

    __tablename__ = "model_settings"

    key: Mapped[str] = mapped_column(primary_key=True)
    value: Mapped[Decimal] = mapped_column(Numeric)
    description: Mapped[str | None]
    updated_by: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="SET NULL")
    )
    updated_at: Mapped[datetime] = mapped_column(server_default=text("now()"))


class ImportRun(Base):
    __tablename__ = "import_runs"

    id: Mapped[int] = id_pk()
    source: Mapped[str] = mapped_column(index=True)
    started_at: Mapped[datetime] = mapped_column(server_default=text("now()"))
    finished_at: Mapped[datetime | None]
    status: Mapped[ImportStatus] = mapped_column(pg_enum(ImportStatus, "import_status"))
    records_in: Mapped[int | None]
    records_upserted: Mapped[int | None]
    http_status: Mapped[int | None] = mapped_column(SmallInteger)
    error: Mapped[str | None]
