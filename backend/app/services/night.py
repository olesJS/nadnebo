"""Night quality scores for a location (SPEC §3 М4, F13), computed on the fly.

Weather comes from `weather_forecasts` of the location's grid cell; a cell without any forecast
for the requested nights (e.g. a location created after the last 3-hourly import) is fetched
once on demand, at most once an hour per cell whatever the outcome.
"""

import logging
from datetime import UTC, date, datetime, timedelta
from functools import lru_cache

from skyfield.api import Loader
from skyfield.jpllib import SpiceKernel
from skyfield.timelib import Timescale
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.astro_core.night import (
    Cloud,
    Coefficients,
    NightScore,
    current_evening,
    moon_crossings,
    night_window,
    score_night,
)
from app.config import get_settings
from app.ingest import open_meteo
from app.models import ImportRun, Location, ModelSetting, WeatherForecast
from app.services.passes import grid_cell

log = logging.getLogger(__name__)

# model_settings keys, named like the Coefficients fields
SETTING_KEYS = ("k_h", "k_m", "k_l", "t_ref_hours")

# For points without a scheduled import: the period of that import.
FORECAST_MAX_AGE = timedelta(hours=3)
NIGHTS = 7  # nights scored and shown; the forecast request is a day longer
# F13: a night whose forecast covers less of the dark time than this is only approximate
FULL_WEATHER_SHARE = 0.9
DEFAULT_BORTLE = 4  # for a point the user has no saved location at


def utcnow() -> datetime:
    return datetime.now(UTC)


@lru_cache
def ephemeris() -> tuple[Timescale, SpiceKernel]:
    """Built-in time scale and DE421, loaded once per process."""
    load = Loader(get_settings().ephemeris_dir, verbose=False)
    return load.timescale(builtin=True), load("de421.bsp")


def coefficients(db: Session) -> Coefficients:
    """F13 coefficients from `model_settings`; a missing key keeps the SPEC default."""
    rows = db.execute(
        select(ModelSetting.key, ModelSetting.value).where(ModelSetting.key.in_(SETTING_KEYS))
    ).all()
    return Coefficients(**{key: float(value) for key, value in rows})


def load_clouds(db: Session, cell: str, start: datetime, end: datetime) -> dict[datetime, Cloud]:
    rows = db.scalars(
        select(WeatherForecast).where(
            WeatherForecast.grid_cell == cell,
            WeatherForecast.forecast_at >= start,
            WeatherForecast.forecast_at <= end,
        )
    ).all()
    return {
        r.forecast_at.astimezone(UTC): Cloud(r.cloud_total, r.cloud_low, r.cloud_mid, r.cloud_high)
        for r in rows
    }


def ensure_forecast(
    db: Session,
    cell: str,
    start: datetime,
    end: datetime,
    now: datetime,
    *,
    max_age: timedelta | None = None,
) -> None:
    """Fetch the cell's forecast if it has none in [start, end] and was not tried within 1 h.

    `max_age` also treats older rows as missing: the scheduled import covers only the cells of
    saved locations, so other points would keep their first forecast forever.
    """
    query = (
        select(func.count())
        .select_from(WeatherForecast)
        .where(
            WeatherForecast.grid_cell == cell,
            WeatherForecast.forecast_at >= start,
            WeatherForecast.forecast_at <= end,
        )
    )
    if max_age is not None:
        query = query.where(WeatherForecast.fetched_at >= now - max_age)
    if db.scalar(query):
        return
    last_try = db.scalar(
        select(func.max(ImportRun.started_at)).where(
            ImportRun.source == open_meteo.source_name(cell)
        )
    )
    if last_try is not None and now - last_try < open_meteo.MIN_INTERVAL:
        return
    with open_meteo.make_client() as client:
        run = open_meteo.import_cell(db, cell, client, now=now)
    log.info("on-demand forecast for %s: %s", cell, run.status)


def score_point(
    db: Session,
    lat: float,
    lon: float,
    elevation_m: float,
    bortle: int,
    cell: str,
    evenings: list[date],
    now: datetime,
    *,
    max_age: timedelta | None = None,
    fetch: bool = True,
) -> tuple[Coefficients, list[NightScore]]:
    """F13 for the consecutive `evenings` at any point whose forecast cell is `cell`.

    `fetch=False` uses only the stored forecast (for nights no forecast can cover).
    """
    start = night_window(evenings[0], lon)[0]
    end = night_window(evenings[-1], lon)[1]

    if fetch:
        ensure_forecast(db, cell, start, end, now, max_age=max_age)
    coef = coefficients(db)
    clouds = load_clouds(db, cell, start, end)
    ts, eph = ephemeris()
    scores = [
        score_night(evening, lat, lon, elevation_m, bortle, clouds, coef, ts, eph)
        for evening in evenings
    ]
    return coef, scores


def site(db: Session, user_id: int, cell: str) -> tuple[int, int]:
    """Bortle class and elevation from the user's own location in the cell, if there is one."""
    location = db.scalar(
        select(Location)
        .where(Location.user_id == user_id, Location.grid_cell == cell)
        .order_by(Location.id)
        .limit(1)
    )
    if location is None:
        return DEFAULT_BORTLE, 0
    return location.bortle, location.elevation_m


def point_night(
    db: Session, user_id: int, lat: float, lon: float, evening: date, now: datetime
) -> tuple[NightScore, datetime | None, datetime | None]:
    """F13 of one night at an arbitrary point, with the moonrise and moonset of that night."""
    cell = grid_cell(lat, lon)
    bortle, elevation_m = site(db, user_id, cell)
    first = current_evening(now, lon)
    covered = first <= evening < first + timedelta(days=NIGHTS)
    _, scores = score_point(
        db,
        lat,
        lon,
        elevation_m,
        bortle,
        cell,
        [evening],
        now,
        max_age=FORECAST_MAX_AGE,
        fetch=covered,
    )
    rise, sett = moon_crossings(evening, lat, lon, elevation_m, *ephemeris())
    return scores[0], rise, sett


def night_scores(
    db: Session, location: Location, now: datetime, *, days: int
) -> tuple[Coefficients, list[NightScore]]:
    """Scores of `days` nights starting from the current one (until 06:00 local solar time)."""
    lat, lon = float(location.lat), float(location.lon)
    first = current_evening(now, lon)
    evenings = [first + timedelta(days=i) for i in range(days)]
    return score_point(
        db, lat, lon, location.elevation_m, location.bortle, location.grid_cell, evenings, now
    )
