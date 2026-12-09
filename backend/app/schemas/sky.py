from datetime import datetime

from pydantic import BaseModel


class SubsolarPoint(BaseModel):
    """Where the Sun is at the zenith at `at` (UTC). Degrees; lon positive east, (−180, 180]."""

    at: datetime
    lat: float
    lon: float
