"""Pass search for an observer.

A pass is the interval during which the satellite is at or above 10° elevation (the visibility
threshold), so rise and set are crossings of El(t) = 10°, not of the geometric horizon.

Algorithm:
1. Coarse grid Δt = 60 s over [t₀, t₀ + duration]; all satellites at once via ``SatrecArray``
   (in blocks, to bound memory). Cost O(|S|·T/Δt).
2. Grid local maxima of El above 10° − margin are candidate culminations; each is refined by
   golden-section search on [tᵢ₋₁, tᵢ₊₁]. Refining near-threshold maxima catches grazing passes
   that peak above 10° between two grid samples.
3. Rise and set are bracketed by the nearest grid samples below 10° and refined by bisection
   to 1 s.
4. The visible part is found by sampling the visibility conditions every 10 s between rise and set.
Passes not complete inside the window (rise before t₀ or set after the end) are dropped.
Steps 2–4 are vectorised across all passes of one satellite.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta

import numpy as np
from numpy.typing import NDArray
from sgp4.api import Satrec

from app.astro_core.constants import SECONDS_PER_DAY
from app.astro_core.frames import look_angles, teme_to_ecef
from app.astro_core.propagation import MAX_HORIZON, propagate, propagate_many
from app.astro_core.sun import sun_look_angles, sun_position_teme
from app.astro_core.timescale import ensure_utc, gmst82, julian_date
from app.astro_core.visibility import MIN_SAT_ELEVATION, is_sunlit, is_visible

Array = NDArray[np.float64]

GRID_STEP_S = 60.0
REFINE_TOL_S = 1.0
VISIBILITY_STEP_S = 10.0
# Grid maxima this far below the threshold are still refined (grazing passes).
GRAZING_MARGIN = np.radians(2.0)
# Satellites propagated together on the coarse grid: 32 × 10 081 × 3 doubles ≈ 8 MB per array.
SAT_BLOCK = 32

_INV_PHI = (np.sqrt(5.0) - 1.0) / 2.0
_BELOW_HORIZON = -np.pi / 2


@dataclass(frozen=True, slots=True)
class Pass:
    """One pass above 10°. Times are UTC; angles are radians (Az 0 = north, clockwise)."""

    norad_id: int
    rise_at: datetime
    culm_at: datetime
    set_at: datetime
    rise_az: float
    set_az: float
    max_el: float
    vis_start_at: datetime | None
    vis_end_at: datetime | None


@dataclass(frozen=True, slots=True)
class _Context:
    start: datetime
    jd0: float
    fr0: float
    lat: float
    lon: float
    h: float

    def fr(self, s: Array) -> Array:
        return self.fr0 + s / SECONDS_PER_DAY

    def look(self, sat: Satrec, s: Array) -> tuple[Array, Array, Array]:
        """Az, El (NaN replaced by −90°) and TEME position at offsets ``s`` seconds from t₀."""
        fr = self.fr(s)
        r = propagate(sat, self.jd0, fr)
        az, el, _ = look_angles(teme_to_ecef(r, gmst82(self.jd0, fr)), self.lat, self.lon, self.h)
        return az, np.nan_to_num(el, nan=_BELOW_HORIZON), r

    def at(self, s: float) -> datetime:
        return self.start + timedelta(seconds=float(s))


def find_passes(
    sats: Sequence[Satrec],
    lat: float,
    lon: float,
    h: float,
    start: datetime,
    duration: timedelta = MAX_HORIZON,
) -> list[Pass]:
    """All complete passes above 10° of ``sats`` for an observer, sorted by rise time.

    Input: satellites; observer φ, λ in radians and h in km; aware ``start``;
    ``duration`` ≤ 7 days (prediction horizon).
    Output: list of ``Pass``; ``vis_*`` is None when no 10 s sample meets the visibility conditions.
    """
    start = ensure_utc(start)
    if not timedelta(0) < duration <= MAX_HORIZON:
        raise ValueError("duration must be in (0, 7 days]")
    jd0, fr0 = julian_date(start)
    ctx = _Context(start, jd0, fr0, float(lat), float(lon), float(h))

    grid = np.arange(0.0, duration.total_seconds() + GRID_STEP_S / 2, GRID_STEP_S)
    fr_grid = ctx.fr(grid)
    theta = gmst82(jd0, fr_grid)

    passes: list[Pass] = []
    for b in range(0, len(sats), SAT_BLOCK):
        block = sats[b : b + SAT_BLOCK]
        r = propagate_many(block, jd0, fr_grid)
        _, el, _ = look_angles(teme_to_ecef(r, theta), ctx.lat, ctx.lon, ctx.h)
        el = np.nan_to_num(el, nan=_BELOW_HORIZON)
        for sat, el_row in zip(block, el, strict=True):
            passes.extend(_satellite_passes(ctx, sat, grid, el_row))
    passes.sort(key=lambda p: (p.rise_at, p.norad_id))
    return passes


def _satellite_passes(ctx: _Context, sat: Satrec, grid: Array, el: Array) -> list[Pass]:
    thr = MIN_SAT_ELEVATION
    n = el.size
    i = np.arange(1, n - 1)
    is_max = (el[i] > el[i - 1]) & (el[i] >= el[i + 1]) & (el[i] > thr - GRAZING_MARGIN)
    idx = i[is_max]
    if idx.size == 0:
        return []

    # Culmination by golden-section search
    t_culm, el_culm = _golden_max(ctx, sat, grid[idx - 1], grid[idx + 1])
    keep = el_culm >= thr
    t_culm, el_culm = t_culm[keep], el_culm[keep]
    if t_culm.size == 0:
        return []

    # Brackets: the last grid sample below 10° before culmination, the first one after it.
    pos = np.arange(n)
    below = el < thr
    last_below = np.maximum.accumulate(np.where(below, pos, -1))
    next_below = np.minimum.accumulate(np.where(below, pos, n)[::-1])[::-1]
    k = np.minimum((t_culm // GRID_STEP_S).astype(np.int64), n - 1)
    left = last_below[k]
    right = next_below[np.minimum(k + 1, n - 1)]
    complete = (left >= 0) & (right < n)
    t_culm, el_culm = t_culm[complete], el_culm[complete]
    left, right = left[complete], right[complete]

    # One pass per bracket (guards against a flat top producing two grid maxima).
    order = np.argsort(-el_culm, kind="stable")
    _, first = np.unique(left[order], return_index=True)
    sel = np.sort(order[first])
    t_culm, el_culm, left, right = t_culm[sel], el_culm[sel], left[sel], right[sel]
    if t_culm.size == 0:
        return []

    # Rise and set by bisection
    t_rise = _bisect(ctx, sat, below_t=grid[left], above_t=t_culm)
    t_set = _bisect(ctx, sat, below_t=grid[right], above_t=t_culm)
    az_rise, _, _ = ctx.look(sat, t_rise)
    az_set, _, _ = ctx.look(sat, t_set)
    vis = _visible_parts(ctx, sat, t_rise, t_set)

    return [
        Pass(
            norad_id=int(sat.satnum),
            rise_at=ctx.at(t_rise[j]),
            culm_at=ctx.at(t_culm[j]),
            set_at=ctx.at(t_set[j]),
            rise_az=float(az_rise[j]),
            set_az=float(az_set[j]),
            max_el=float(el_culm[j]),
            vis_start_at=None if vis[j] is None else ctx.at(vis[j][0]),
            vis_end_at=None if vis[j] is None else ctx.at(vis[j][1]),
        )
        for j in range(t_culm.size)
    ]


def _golden_max(ctx: _Context, sat: Satrec, a: Array, b: Array) -> tuple[Array, Array]:
    """Maximum of El on each interval [a, b] (unimodal) by golden-section search to 1 s."""
    a, b = a.astype(np.float64), b.astype(np.float64)
    c = b - _INV_PHI * (b - a)
    d = a + _INV_PHI * (b - a)
    fc = ctx.look(sat, c)[1]
    fd = ctx.look(sat, d)[1]
    while np.max(b - a) > REFINE_TOL_S:
        go_left = fc > fd  # maximum in [a, d]
        a = np.where(go_left, a, c)
        b = np.where(go_left, d, b)
        p = np.where(go_left, b - _INV_PHI * (b - a), a + _INV_PHI * (b - a))
        fp = ctx.look(sat, p)[1]
        c, d, fc, fd = (
            np.where(go_left, p, d),
            np.where(go_left, c, p),
            np.where(go_left, fp, fd),
            np.where(go_left, fc, fp),
        )
    t = (a + b) / 2.0
    return t, ctx.look(sat, t)[1]


def _bisect(ctx: _Context, sat: Satrec, below_t: Array, above_t: Array) -> Array:
    """Moments where El crosses 10° between ``below_t`` (El < 10°) and ``above_t`` (≥ 10°)."""
    lo, hi = below_t.astype(np.float64), above_t.astype(np.float64)
    while np.max(np.abs(hi - lo)) > REFINE_TOL_S:
        mid = (lo + hi) / 2.0
        above = ctx.look(sat, mid)[1] >= MIN_SAT_ELEVATION
        hi = np.where(above, mid, hi)
        lo = np.where(above, lo, mid)
    return (lo + hi) / 2.0


def _visible_parts(
    ctx: _Context, sat: Satrec, t_rise: Array, t_set: Array
) -> list[tuple[float, float] | None]:
    """First and last 10 s sample of each pass that meets the visibility conditions, or None."""
    samples = [
        np.append(np.arange(r, s, VISIBILITY_STEP_S), s) for r, s in zip(t_rise, t_set, strict=True)
    ]
    s_all = np.concatenate(samples)
    _, el, r_teme = ctx.look(sat, s_all)
    fr = ctx.fr(s_all)
    _, el_sun = sun_look_angles(ctx.jd0, fr, ctx.lat, ctx.lon, ctx.h)
    sunlit = is_sunlit(r_teme, sun_position_teme(ctx.jd0, fr))
    visible = is_visible(el, el_sun, sunlit)

    result: list[tuple[float, float] | None] = []
    split_at = np.cumsum([x.size for x in samples])[:-1]
    for s, v in zip(samples, np.split(visible, split_at), strict=True):
        hits = np.flatnonzero(v)
        result.append(None if hits.size == 0 else (float(s[hits[0]]), float(s[hits[-1]])))
    return result
