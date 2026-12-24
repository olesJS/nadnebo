from datetime import date, datetime

from pydantic import BaseModel


class NightCoefficients(BaseModel):
    """Night index coefficients in use (from `model_settings`)."""

    k_h: float
    k_m: float
    k_l: float
    t_ref_hours: float


class NightHour(BaseModel):
    """Forecast for one UTC hour of the dark time; percent, null when unknown."""

    at: datetime
    cloud_total: int | None
    cloud_low: int | None
    cloud_mid: int | None
    cloud_high: int | None
    cloud_eff: float | None  # C_eff = max(low, mid, k_h·high)


class NightScoreOut(BaseModel):
    """One night. `q` is null when the dark time has no forecast; 0 when it is not dark.

    Factors w_* are in [0, 1]; Q = 100·w_c·w_m·w_l·w_d.
    """

    date: date  # evening, local mean solar date
    dark_start: datetime | None  # astronomical darkness (Sun < −18°), UTC
    dark_end: datetime | None
    dark_hours: float
    q: float | None
    w_c: float | None  # clouds
    w_m: float  # Moon
    w_l: float  # light pollution
    w_d: float  # length of darkness
    mean_cloud_eff: float | None
    weather_share: float  # share of the dark time covered by the forecast
    moon_fraction: float | None  # mean illuminated fraction over the dark time
    moon_up_share: float | None  # share of the dark time with the Moon above the horizon
    bortle: int
    hours: list[NightHour]


class PointNight(NightScoreOut):
    """One night at an arbitrary point; the first rise and set of the Moon, local noon to noon."""

    moonrise: datetime | None
    moonset: datetime | None


class NightScores(BaseModel):
    location_id: int
    grid_cell: str
    coefficients: NightCoefficients
    nights: list[NightScoreOut]
