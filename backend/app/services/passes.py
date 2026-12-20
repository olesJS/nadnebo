"""Pass cache and queries (SPEC §5 "Кеш прольотів", F10).

Passes are computed for LEO objects only (F16) for the centre of a 0.1° grid cell at sea
level; the visible ones are stored in `pass_predictions`. A cell is recomputed (a) after an
orbit import, for cells that hold a location, and (b) on demand for a guest when its cache is
older than 6 h. One process-wide lock serialises computations (the backend is a single process)
so concurrent requests for the same cell compute once.
"""

import logging
import threading
from collections import defaultdict
from datetime import UTC, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal

import numpy as np
from sqlalchemy import delete, func, insert, or_, select
from sqlalchemy.orm import Session

from app.astro_core.frames import look_angles, teme_to_ecef
from app.astro_core.passes import find_passes
from app.astro_core.propagation import MAX_HORIZON, is_stale, propagate, satrec_from_omm
from app.astro_core.timescale import gmst82, julian_date
from app.astro_core.track import Track, min_visible_magnitude, sample_track
from app.core.errors import ApiError
from app.models import Location, OrbitalElements, PassPrediction, Satellite
from app.services import catalog, ical

log = logging.getLogger(__name__)

CACHE_TTL = timedelta(hours=6)
_TENTH = Decimal("0.1")
_lock = threading.Lock()


def utcnow() -> datetime:
    return datetime.now(UTC)


def grid_cell(lat: float | Decimal, lon: float | Decimal) -> str:
    """Cache key "49.8:24.0"; rounds half away from zero like the SQL `round(numeric, 1)`."""

    def part(x: float | Decimal) -> str:
        r = Decimal(str(x)).quantize(_TENTH, rounding=ROUND_HALF_UP)
        return str(abs(r) if r == 0 else r)  # numeric has no "-0.0"

    return f"{part(lat)}:{part(lon)}"


def cell_center(cell: str) -> tuple[float, float]:
    lat, lon = cell.split(":")
    return float(lat), float(lon)


def _cached_at(db: Session, cell: str) -> datetime | None:
    return db.scalar(
        select(func.max(PassPrediction.computed_at)).where(PassPrediction.grid_cell == cell)
    )


def compute_cell(db: Session, cell: str, now: datetime) -> int:
    """Replace the cached passes of ``cell`` with a fresh 7-day search; returns the row count."""
    lat, lon = cell_center(cell)
    rows = [
        (sat.norad_id, el)
        for sat, el in catalog.current_elements(db, None)
        if not is_stale(el.epoch, now)  # F1: elements older than 14 days are not predicted
        # F16: only LEO objects make naked-eye passes; MEO/GEO/HEO stay on the globe only.
        and catalog.orbit_type_of(el) == "LEO"
    ]
    std_mags = {
        n: None if m is None else float(m)
        for n, m in db.execute(
            select(Satellite.norad_id, Satellite.std_magnitude).where(
                Satellite.norad_id.in_([n for n, _ in rows])
            )
        )
    }
    satrecs = {}
    for norad_id, el in rows:
        try:
            satrecs[norad_id] = (satrec_from_omm(el.raw_omm), el)
        except (KeyError, ValueError):
            log.warning("skipping satellite %s: unusable OMM", norad_id)

    found = find_passes(
        [sat for sat, _ in satrecs.values()],
        np.radians(lat),
        np.radians(lon),
        0.0,
        now,
        MAX_HORIZON,
    )
    # Lists, tracks and F15 use visible passes only, so invisible ones are not stored; a cell
    # without any visible pass (e.g. a polar summer) keeps one so its cache time is known.
    visible = [p for p in found if p.vis_start_at is not None and p.vis_end_at is not None]
    predictions = []
    for p in visible or found[:1]:
        sat, el = satrecs[p.norad_id]
        min_mag = None
        # Without a standard magnitude (F11) every sample is unknown: skip the track.
        if std_mags[p.norad_id] is not None and p.vis_start_at and p.vis_end_at:
            track = sample_track(
                sat,
                std_mags[p.norad_id],
                np.radians(lat),
                np.radians(lon),
                0.0,
                p.vis_start_at,
                p.vis_end_at,
            )
            min_mag = min_visible_magnitude(track)
        predictions.append(
            dict(
                grid_cell=cell,
                norad_id=p.norad_id,
                elements_id=el.id,
                rise_at=p.rise_at,
                culm_at=p.culm_at,
                set_at=p.set_at,
                rise_az=float(np.degrees(p.rise_az)),
                set_az=float(np.degrees(p.set_az)),
                max_el=float(np.degrees(p.max_el)),
                vis_start_at=p.vis_start_at,
                vis_end_at=p.vis_end_at,
                min_magnitude=min_mag,
                computed_at=now,
            )
        )
    db.execute(delete(PassPrediction).where(PassPrediction.grid_cell == cell))
    if predictions:  # Core bulk insert: thousands of rows, no ORM identity bookkeeping
        db.execute(insert(PassPrediction), predictions)
    db.commit()
    return len(predictions)


def refresh_cell(db: Session, cell: str, now: datetime, *, newer_than: datetime) -> bool:
    """Compute ``cell`` unless its cache was computed at or after ``newer_than``."""

    def fresh() -> bool:
        at = _cached_at(db, cell)
        return at is not None and at >= newer_than

    if fresh():
        return False
    with _lock:
        if fresh():  # another request finished while we waited
            return False
        compute_cell(db, cell, now)
        return True


def recompute_location_cells(db: Session, now: datetime | None = None) -> int:
    """After an orbit import: recompute cells that hold a location and predate the new elements."""
    now = now or utcnow()
    latest = db.scalar(select(func.max(OrbitalElements.fetched_at)))
    if latest is None:
        return 0
    cells = db.scalars(select(Location.grid_cell).distinct().order_by(Location.grid_cell)).all()
    done = 0
    for cell in cells:
        try:
            done += refresh_cell(db, cell, now, newer_than=latest)
        except Exception:  # one bad cell must not block the others
            db.rollback()
            log.exception("could not recompute passes for cell %s", cell)
    return done


def ensure_cell(db: Session, cell: str, now: datetime) -> None:
    """Compute ``cell`` on the fly if it is not cached or the cache is older than 6 h."""
    refresh_cell(db, cell, now, newer_than=now - CACHE_TTL)


def list_passes(
    db: Session, cell: str, now: datetime, *, days: int, max_mag: float | None
) -> tuple[list[tuple[PassPrediction, str]], datetime | None]:
    """Visible passes of the cell that have not ended and start within ``days`` days.

    Passes of objects with unknown brightness are kept when ``max_mag`` is given.
    """
    query = (
        select(PassPrediction, Satellite.name)
        .join(Satellite, Satellite.norad_id == PassPrediction.norad_id)
        .where(
            PassPrediction.grid_cell == cell,
            PassPrediction.vis_start_at.is_not(None),
            PassPrediction.set_at > now,
            PassPrediction.rise_at < now + timedelta(days=days),
        )
        .order_by(PassPrediction.rise_at, PassPrediction.norad_id)
    )
    if max_mag is not None:
        query = query.where(
            or_(PassPrediction.min_magnitude.is_(None), PassPrediction.min_magnitude <= max_mag)
        )
    return [(p, name) for p, name in db.execute(query).all()], _cached_at(db, cell)


def visible_azimuths(db: Session, preds: list[PassPrediction]) -> dict[int, tuple[float, float]]:
    """Azimuth in degrees where each visible pass of one cell appears and disappears, by pass id.

    These differ from `rise_az`/`set_az` (the horizon crossings) when the satellite is below 10°,
    in Earth's shadow or in a bright sky at either end (F8). All moments of one element set are
    propagated in one vectorised call: a list holds over a thousand passes.
    """
    if not preds:
        return {}
    lat, lon = np.radians(cell_center(preds[0].grid_cell))
    by_elements: dict[int, list[PassPrediction]] = defaultdict(list)
    for p in preds:
        by_elements[p.elements_id].append(p)
    elements = db.scalars(select(OrbitalElements).where(OrbitalElements.id.in_(by_elements)))

    result = {}
    for el in elements:
        group = by_elements[el.id]
        moments = [julian_date(t) for p in group for t in (p.vis_start_at, p.vis_end_at)]
        jd, fr = np.array(moments).T
        r_teme = propagate(satrec_from_omm(el.raw_omm), jd, fr)  # F1
        az, _, _ = look_angles(teme_to_ecef(r_teme, gmst82(jd, fr)), lat, lon, 0.0)  # F3–F6
        for p, (a_start, a_end) in zip(group, np.degrees(az).reshape(-1, 2), strict=True):
            result[p.id] = (float(a_start), float(a_end))
    return result


def pass_track(db: Session, pass_id: int) -> tuple[PassPrediction, str, Track]:
    """Samples of a cached pass from rise to set every 10 s (Az, El, magnitude)."""
    pred = db.get(PassPrediction, pass_id)
    if pred is None:
        raise ApiError(404, "pass_not_found", "Проліт не знайдено (кеш міг оновитися)")
    elements = db.get(OrbitalElements, pred.elements_id)
    sat = db.get(Satellite, pred.norad_id)
    assert elements is not None and sat is not None  # FK ON DELETE CASCADE
    lat, lon = cell_center(pred.grid_cell)
    track = sample_track(
        satrec_from_omm(elements.raw_omm),
        None if sat.std_magnitude is None else float(sat.std_magnitude),
        np.radians(lat),
        np.radians(lon),
        0.0,
        pred.rise_at,
        pred.set_at,
    )
    return pred, sat.name, track


ZENITH_EL = 85.0  # degrees; above this a pass has no meaningful culmination azimuth


def pass_calendar(db: Session, pass_id: int) -> str:
    """The visible part of a cached pass as an .ics file; the place is the cache cell centre."""
    pred, name, track = pass_track(db, pass_id)
    start = pred.vis_start_at or pred.rise_at
    end = pred.vis_end_at or pred.set_at
    if pred.vis_start_at:
        az_start, az_end = visible_azimuths(db, [pred])[pred.id]
    else:
        az_start, az_end = pred.rise_az, pred.set_az
    culm_idx = int(np.argmin([abs((t - pred.culm_at).total_seconds()) for t in track.times]))
    culm_az = float(np.degrees(track.az[culm_idx])) % 360
    lat, lon = cell_center(pred.grid_cell)
    # Near the zenith the azimuth is undefined, so it is not shown.
    if pred.max_el > ZENITH_EL:
        culm = f"Кульмінація: висота {pred.max_el:.0f}° (у зеніті)"
    else:
        culm = f"Кульмінація: азимут {culm_az:.0f}°, висота {pred.max_el:.0f}°"
    mag = "невідома" if pred.min_magnitude is None else f"{pred.min_magnitude:.1f} mag"
    lines = [
        f"З'явиться: азимут {az_start:.0f}°",
        culm,
        f"Зникне: азимут {az_end:.0f}°",
        f"Яскравість: {mag}",
    ]
    return ical.build_event(
        uid=f"pass-{pred.id}@nadnebo",
        start=start,
        end=end,
        summary=f"Проліт {name}",
        description="\n".join(lines),
        location=f"{lat:.1f}, {lon:.1f}",
    )
