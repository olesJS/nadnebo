from typing import Annotated

import numpy as np
from fastapi import APIRouter, Query, Response
from sqlalchemy import select

from app.api.deps import CurrentUser, DbSession
from app.astro_core.track import TRACK_STEP_S
from app.core.errors import ApiError
from app.models import Location
from app.schemas.passes import PassList, PassOut, PassTrack, TrackPoint
from app.services import passes as service

router = APIRouter(prefix="/passes", tags=["passes"])

Days = Annotated[int, Query(ge=1, le=7)]
MaxMag = Annotated[float | None, Query(ge=-10, le=15)]


def _list(db: DbSession, cell: str, days: int, max_mag: float | None) -> PassList:
    rows, computed_at = service.list_passes(db, cell, service.utcnow(), days=days, max_mag=max_mag)
    azimuths = service.visible_azimuths(db, [p for p, _ in rows])
    return PassList(
        grid_cell=cell,
        computed_at=computed_at,
        items=[
            PassOut(
                id=p.id,
                norad_id=p.norad_id,
                name=name,
                rise_at=p.rise_at,
                culm_at=p.culm_at,
                set_at=p.set_at,
                rise_az=p.rise_az,
                set_az=p.set_az,
                max_el=p.max_el,
                vis_start_at=p.vis_start_at,
                vis_end_at=p.vis_end_at,
                vis_start_az=round(azimuths[p.id][0], 2),
                vis_end_az=round(azimuths[p.id][1], 2),
                min_magnitude=p.min_magnitude,
            )
            for p, name in rows
        ],
    )


@router.get("")
def location_passes(
    db: DbSession,
    user: CurrentUser,
    location_id: int,
    days: Days = 7,
    max_mag: MaxMag = None,
) -> PassList:
    """Visible passes for one of the user's own locations (cache is kept fresh after imports)."""
    location = db.scalar(
        select(Location).where(Location.id == location_id, Location.user_id == user.id)
    )
    if location is None:
        raise ApiError(404, "location_not_found", "Локацію не знайдено")
    now = service.utcnow()
    # Normally kept fresh by the post-import recompute; this fills a new or stale cell.
    service.ensure_cell(db, location.grid_cell, now)
    return _list(db, location.grid_cell, days, max_mag)


@router.get("/point")
def point_passes(
    db: DbSession,
    lat: Annotated[float, Query(ge=-90, le=90)],
    lon: Annotated[float, Query(ge=-180, le=180)],
    days: Days = 7,
    max_mag: MaxMag = None,
) -> PassList:
    """Visible passes for a guest-entered point; computed on the fly, cached for 6 h."""
    cell = service.grid_cell(lat, lon)
    service.ensure_cell(db, cell, service.utcnow())
    return _list(db, cell, days, max_mag)


@router.get("/{pass_id}/track")
def pass_track(pass_id: int, db: DbSession) -> PassTrack:
    pred, name, track = service.pass_track(db, pass_id)
    points = [
        TrackPoint(
            t=t,
            az=round(float(np.degrees(az)), 2),
            el=round(float(np.degrees(el)), 2),
            mag=None if np.isnan(m) else round(float(m), 2),
        )
        for t, az, el, m in zip(track.times, track.az, track.el, track.mag, strict=True)
    ]
    return PassTrack(
        pass_id=pred.id, norad_id=pred.norad_id, name=name, step_s=TRACK_STEP_S, points=points
    )


@router.get("/{pass_id}.ics")
def pass_ics(pass_id: int, db: DbSession) -> Response:
    return Response(
        service.pass_calendar(db, pass_id),
        media_type="text/calendar; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="pass-{pass_id}.ics"'},
    )
