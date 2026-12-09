from typing import Annotated

import numpy as np
from fastapi import APIRouter, Query
from pydantic import AwareDatetime

from app.astro_core.sun import subsolar_point
from app.astro_core.timescale import ensure_utc, julian_date
from app.schemas.sky import SubsolarPoint
from app.services.passes import utcnow

router = APIRouter(prefix="/sky", tags=["sky"])


@router.get("/sun")
def sun(at: Annotated[AwareDatetime | None, Query()] = None) -> SubsolarPoint:
    """Subsolar point for the globe's day/night terminator; `at` defaults to now."""
    moment = ensure_utc(at) if at is not None else utcnow()
    lat, lon = subsolar_point(*julian_date(moment))
    return SubsolarPoint(
        at=moment,
        lat=round(float(np.degrees(lat)), 4),
        lon=round(float(np.degrees(lon)), 4),
    )
