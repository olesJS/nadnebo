from dataclasses import asdict
from datetime import date, timedelta
from typing import Annotated

from fastapi import APIRouter, Query
from sqlalchemy import select

from app.api.deps import CurrentUser, DbSession
from app.astro_core.night import NightScore
from app.core.errors import ApiError
from app.models import Location
from app.schemas.night import (
    NightCoefficients,
    NightHour,
    NightScoreOut,
    NightScores,
    PointNight,
)
from app.services import night as service

router = APIRouter(tags=["sky"])

MAX_PAST = timedelta(days=366)
MAX_AHEAD = timedelta(days=2 * 366)


def _r(x: float | None, digits: int) -> float | None:
    return None if x is None else round(x, digits)


def _night(s: NightScore) -> NightScoreOut:
    qual = s.quality
    return NightScoreOut(
        date=s.evening,
        dark_start=s.dark_start,
        dark_end=s.dark_end,
        dark_hours=round(s.dark_hours, 2),
        q=_r(qual.q, 1),
        w_c=_r(qual.w_c, 3),
        w_m=round(qual.w_m, 3),
        w_l=round(qual.w_l, 3),
        w_d=round(qual.w_d, 3),
        mean_cloud_eff=_r(s.mean_cloud_eff, 1),
        weather_share=round(s.weather_share, 3),
        moon_fraction=_r(s.moon_fraction, 3),
        moon_up_share=_r(s.moon_up_share, 3),
        bortle=s.bortle,
        hours=[
            NightHour(
                at=h.at,
                cloud_total=h.cloud.total if h.cloud else None,
                cloud_low=h.cloud.low if h.cloud else None,
                cloud_mid=h.cloud.mid if h.cloud else None,
                cloud_high=h.cloud.high if h.cloud else None,
                cloud_eff=_r(h.effective, 1),
            )
            for h in s.hours
        ],
    )


@router.get("/night-scores")
def night_scores(
    db: DbSession,
    user: CurrentUser,
    location_id: int,
    days: Annotated[int, Query(ge=1, le=service.NIGHTS)] = service.NIGHTS,
) -> NightScores:
    """Night quality index F13 for the coming nights at one of the user's own locations."""
    location = db.scalar(
        select(Location).where(Location.id == location_id, Location.user_id == user.id)
    )
    if location is None:
        raise ApiError(404, "location_not_found", "Локацію не знайдено")
    coef, scores = service.night_scores(db, location, service.utcnow(), days=days)
    return NightScores(
        location_id=location.id,
        grid_cell=location.grid_cell,
        coefficients=NightCoefficients(**asdict(coef)),
        nights=[_night(s) for s in scores],
    )


@router.get("/night-scores/point")
def point_night(
    db: DbSession,
    user: CurrentUser,
    lat: Annotated[float, Query(ge=-90, le=90)],
    lon: Annotated[float, Query(ge=-180, le=180)],
    evening: Annotated[date, Query(alias="date")],
) -> PointNight:
    """Night quality F13 for any point and the night that starts on `date`.

    `q` is null when no forecast covers the night. Signed-in users only: a new point makes the
    server request Open-Meteo.
    """
    now = service.utcnow()
    if not -MAX_PAST <= evening - now.date() <= MAX_AHEAD:  # DE421 and the use case are bounded
        raise ApiError(422, "date_out_of_range", "Дата поза допустимим діапазоном")
    score, rise, sett = service.point_night(db, user.id, lat, lon, evening, now)
    return PointNight(**_night(score).model_dump(), moonrise=rise, moonset=sett)
