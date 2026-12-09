from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    BigInteger,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    SmallInteger,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, id_pk


class Satellite(Base):
    __tablename__ = "satellites"

    norad_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    name: Mapped[str]
    intl_designator: Mapped[str | None]
    std_magnitude: Mapped[Decimal | None] = mapped_column(Numeric(4, 2))
    std_mag_source: Mapped[str | None]
    description: Mapped[str | None]
    is_featured: Mapped[bool] = mapped_column(server_default=text("false"))


class SatelliteGroup(Base):
    __tablename__ = "satellite_groups"

    id: Mapped[int] = id_pk()
    code: Mapped[str] = mapped_column(unique=True)
    title: Mapped[str]
    celestrak_group: Mapped[str]
    refresh_hours: Mapped[int] = mapped_column(SmallInteger, server_default=text("6"))
    is_active: Mapped[bool] = mapped_column(server_default=text("true"))


class SatelliteGroupMember(Base):
    __tablename__ = "satellite_group_members"

    group_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("satellite_groups.id", ondelete="CASCADE"), primary_key=True
    )
    norad_id: Mapped[int] = mapped_column(
        ForeignKey("satellites.norad_id", ondelete="CASCADE"), primary_key=True
    )


class OrbitalElements(Base):
    """One row per fetched OMM epoch: the full history is kept."""

    __tablename__ = "orbital_elements"
    __table_args__ = (UniqueConstraint("norad_id", "epoch"),)

    id: Mapped[int] = id_pk()
    norad_id: Mapped[int] = mapped_column(ForeignKey("satellites.norad_id", ondelete="CASCADE"))
    epoch: Mapped[datetime]
    mean_motion: Mapped[float]
    eccentricity: Mapped[float]
    inclination: Mapped[float]
    raan: Mapped[float]
    arg_perigee: Mapped[float]
    mean_anomaly: Mapped[float]
    bstar: Mapped[float]
    raw_omm: Mapped[dict[str, Any]] = mapped_column(JSONB)
    fetched_at: Mapped[datetime] = mapped_column(server_default=text("now()"))


Index(
    "ix_orbital_elements_norad_id_epoch",
    OrbitalElements.norad_id,
    OrbitalElements.epoch.desc(),
)


class PassPrediction(Base):
    """Pass cache per grid cell (SPEC §5, F10)."""

    __tablename__ = "pass_predictions"
    __table_args__ = (Index("ix_pass_predictions_grid_cell_rise_at", "grid_cell", "rise_at"),)

    id: Mapped[int] = id_pk()
    grid_cell: Mapped[str]
    norad_id: Mapped[int] = mapped_column(ForeignKey("satellites.norad_id", ondelete="CASCADE"))
    elements_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("orbital_elements.id", ondelete="CASCADE")
    )
    rise_at: Mapped[datetime]
    culm_at: Mapped[datetime]
    set_at: Mapped[datetime]
    rise_az: Mapped[float]
    set_az: Mapped[float]
    max_el: Mapped[float]
    vis_start_at: Mapped[datetime | None]
    vis_end_at: Mapped[datetime | None]
    min_magnitude: Mapped[float | None]
    computed_at: Mapped[datetime] = mapped_column(server_default=text("now()"))
