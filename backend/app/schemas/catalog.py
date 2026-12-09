from datetime import datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict

from app.models.enums import ImportStatus


class SatelliteOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    norad_id: int
    name: str
    intl_designator: str | None
    std_magnitude: Decimal | None
    is_featured: bool
    groups: list[str]


class SatellitePage(BaseModel):
    items: list[SatelliteOut]
    total: int
    page: int
    page_size: int


class ElementsOut(BaseModel):
    epoch: datetime
    mean_motion: float
    eccentricity: float
    inclination: float
    raan: float
    arg_perigee: float
    mean_anomaly: float
    bstar: float
    fetched_at: datetime


class SatelliteDetail(SatelliteOut):
    std_mag_source: str | None
    description: str | None
    elements: ElementsOut | None


class CurrentElement(BaseModel):
    norad_id: int
    name: str
    epoch: datetime
    omm: dict[str, Any]


class CurrentElements(BaseModel):
    group: str | None
    count: int
    items: list[CurrentElement]


class ImportRunOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    source: str
    started_at: datetime
    finished_at: datetime | None
    status: ImportStatus
    records_in: int | None
    records_upserted: int | None
    http_status: int | None
    error: str | None
