from datetime import datetime

from pydantic import BaseModel


class PassOut(BaseModel):
    """A visible pass. Angles in degrees (Az 0 = north, clockwise); times UTC.

    `min_magnitude` is null when the object's brightness is unknown.
    """

    id: int
    norad_id: int
    name: str
    rise_at: datetime
    culm_at: datetime
    set_at: datetime
    rise_az: float
    set_az: float
    max_el: float
    vis_start_at: datetime  # only visible passes are returned (F8)
    vis_end_at: datetime
    vis_start_az: float  # where to look when it appears / disappears
    vis_end_az: float
    min_magnitude: float | None


class PassList(BaseModel):
    grid_cell: str
    computed_at: datetime | None
    items: list[PassOut]


class TrackPoint(BaseModel):
    t: datetime
    az: float
    el: float
    mag: float | None  # null: brightness unknown or the satellite is in Earth's shadow


class PassTrack(BaseModel):
    pass_id: int
    norad_id: int
    name: str
    step_s: float
    points: list[TrackPoint]
