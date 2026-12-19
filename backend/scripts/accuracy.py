"""Generate ``app/data/accuracy.json``: our math (astro_core) against Skyfield (SPEC §5 "Accuracy").

Run with ``make accuracy``. The sample generators and seeds repeat the reference tests in
``tests/astro`` so the numbers match what ``make test`` prints. Skyfield is used only here and in
the tests; the API serves the committed file and never calls Skyfield (CLAUDE.md).
"""

import json
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

import numpy as np
import skyfield
from skyfield.api import EarthSatellite, Loader, Star, load, wgs84

from app.astro_core.frames import geodetic_to_ecef, look_angles, teme_to_ecef
from app.astro_core.magnitude import phase_angle
from app.astro_core.passes import find_passes
from app.astro_core.propagation import satrec_from_omm
from app.astro_core.stars import star_look_angles
from app.astro_core.sun import sun_look_angles, sun_position_teme
from app.astro_core.timescale import gmst82, julian_date
from app.astro_core.visibility import is_sunlit

BACKEND = Path(__file__).resolve().parents[1]
OUT = BACKEND / "app" / "data" / "accuracy.json"
FIXTURE = BACKEND / "tests" / "fixtures" / "omm_sample.json"
EPHEMERIS_DIR = BACKEND / "data" / "ephemeris"

N = 1000
# TT − UT1 fixed so that UT1 = UTC, the time scale of astro_core (same as tests/astro/conftest.py).
DELTA_T_UT1_EQ_UTC = 69.184
PASS_START = datetime(2026, 12, 9, tzinfo=UTC)
PASS_DAYS = 7
OBSERVERS = {
    "Kyiv": (50.45, 30.52, 0.18),
    "Quito": (-0.18, -78.47, 2.85),
    "Tromso": (69.65, 18.96, 0.0),
    "Cape Town": (-33.92, 18.42, 0.0),
}


def sig(x: float) -> float:
    return float(f"{x:.4g}")


def check(cid, name, formulas, requirement, unit, errors) -> dict:
    errors = np.asarray(errors, dtype=float)
    return {
        "id": cid,
        "name": name,
        "formulas": formulas,
        "requirement": requirement,
        "unit": unit,
        "n": int(errors.size),
        "max": sig(errors.max()),
        "mean": sig(errors.mean()),
    }


def separation_deg(u, v):
    u = u / np.linalg.norm(u, axis=-1, keepdims=True)
    v = v / np.linalg.norm(v, axis=-1, keepdims=True)
    return np.degrees(np.arccos(np.clip(np.sum(u * v, axis=-1), -1.0, 1.0)))


def altaz_to_vec(az, el):
    return np.stack([np.cos(el) * np.sin(az), np.cos(el) * np.cos(az), np.sin(el)], axis=-1)


def random_observers(rng, n):
    lat = np.degrees(np.arcsin(rng.uniform(-1, 1, n)))
    lon = rng.uniform(-180, 180, n)
    h_km = rng.uniform(0, 3, n)
    return lat, lon, h_km


def random_jd(rng, n):
    start, _ = julian_date(datetime(2020, 1, 1, tzinfo=UTC))
    end, _ = julian_date(datetime(2031, 1, 1, tzinfo=UTC))
    return rng.uniform(start, end, n)


def load_sats(ts, records):
    return [(satrec_from_omm(f), EarthSatellite.from_omm(ts, f)) for f in records]


def moment_of(sky_sat, offset_s):
    return sky_sat.epoch.utc_datetime() + timedelta(seconds=float(offset_s))


def check_satellite_az_el(ts, sats):  # tests/astro/test_frames.py
    rng = np.random.default_rng(42)
    lat, lon, h_km = random_observers(rng, N)
    sat_idx = rng.integers(0, len(sats), N)
    offsets_s = rng.uniform(-3 * 86400, 3 * 86400, N)
    d_el, d_az = [], []
    for i in range(N):
        satrec, sky_sat = sats[sat_idx[i]]
        moment = moment_of(sky_sat, offsets_s[i])
        jd, fr = julian_date(moment)
        _, r_teme, _ = satrec.sgp4(jd, fr)  # F1
        r_ecef = teme_to_ecef(r_teme, gmst82(jd, fr))
        az, el, _ = look_angles(r_ecef, np.radians(lat[i]), np.radians(lon[i]), h_km[i])
        topos = wgs84.latlon(lat[i], lon[i], elevation_m=h_km[i] * 1000)
        ref_alt, ref_az, _ = (sky_sat - topos).at(ts.from_datetime(moment)).altaz()
        d_el.append(abs(np.degrees(el) - ref_alt.degrees))
        if abs(ref_alt.degrees) < 85:  # azimuth is ill-defined near zenith and nadir
            d_az.append(abs((np.degrees(az) - ref_az.degrees + 180) % 360 - 180))
    f = "F1, F3, F4, F5, F6"
    return [
        check("sat_el", "Елевація супутника", f, 0.05, "°", d_el),
        check("sat_az", "Азимут супутника", f, 0.05, "°", d_az),
    ]


def skyfield_passes(sat, observer, ts):
    t0 = ts.from_datetime(PASS_START)
    t1 = ts.from_datetime(PASS_START + timedelta(days=PASS_DAYS))
    times, events = sat.find_events(observer, t0, t1, altitude_degrees=10.0)
    passes, current = [], None
    for t, ev in zip(times, events, strict=True):
        if ev == 0:
            current = [t.utc_datetime()]
        elif ev == 1 and current is not None and len(current) == 1:
            current.append(t.utc_datetime())
        elif ev == 2 and current is not None and len(current) == 2:
            passes.append((*current, t.utc_datetime()))
            current = None
        else:
            current = None
    return passes


def check_passes(ts, records):  # tests/astro/test_passes.py
    diffs = []
    for lat, lon, h in OBSERVERS.values():
        observer = wgs84.latlon(lat, lon, elevation_m=h * 1000)
        sats = [satrec_from_omm(f) for f in records]
        ours = find_passes(
            sats, np.radians(lat), np.radians(lon), h, PASS_START, timedelta(days=PASS_DAYS)
        )
        for fields, sat in zip(records, sats, strict=True):
            ref = skyfield_passes(EarthSatellite.from_omm(ts, fields), observer, ts)
            mine = [p for p in ours if p.norad_id == sat.satnum]
            if len(mine) != len(ref):
                raise SystemExit(f"pass count differs for {fields['OBJECT_NAME']}")
            for p, (rise, culm, set_) in zip(mine, ref, strict=True):
                for a, b in ((p.rise_at, rise), (p.culm_at, culm), (p.set_at, set_)):
                    diffs.append(abs((a - b).total_seconds()))
    return [check("passes", "Схід, кульмінація, захід", "F1, F10", 2.0, "с", diffs)]


def check_sun(ts, eph):  # tests/astro/test_sun.py
    jd = random_jd(np.random.default_rng(7), N)
    ours = sun_position_teme(jd)
    t = ts.ut1_jd(jd)
    ra, dec, _ = eph["earth"].at(t).observe(eph["sun"]).apparent().radec(epoch="date")
    ref = np.stack(
        [
            np.cos(dec.radians) * np.cos(ra.radians),
            np.cos(dec.radians) * np.sin(ra.radians),
            np.sin(dec.radians),
        ],
        axis=-1,
    )
    geo = separation_deg(ours, ref)

    rng = np.random.default_rng(11)
    jd = random_jd(rng, N)
    lat, lon, h_km = random_observers(rng, N)
    az, el = sun_look_angles(jd, 0.0, np.radians(lat), np.radians(lon), h_km)
    ref_az, ref_el = np.empty(N), np.empty(N)
    for i in range(N):
        observer = eph["earth"] + wgs84.latlon(lat[i], lon[i], elevation_m=h_km[i] * 1000)
        alt, azimuth, _ = observer.at(ts.ut1_jd(jd[i])).observe(eph["sun"]).apparent().altaz()
        ref_az[i], ref_el[i] = azimuth.radians, alt.radians
    horiz = separation_deg(altaz_to_vec(az, el), altaz_to_vec(ref_az, ref_el))
    return [
        check("sun_geo", "Сонце: напрямок (геоцентрично)", "F7", 0.02, "°", geo),
        check("sun_azel", "Сонце: Az/El", "F4, F6, F7", 0.02, "°", horiz),
    ]


def check_shadow(ts, eph, sats):  # tests/astro/test_visibility.py
    rng = np.random.default_rng(21)
    sat_idx = rng.integers(0, len(sats), N)
    offsets_s = rng.uniform(-3 * 86400, 3 * 86400, N)
    ours, ref = np.empty(N, bool), np.empty(N, bool)
    for i in range(N):
        satrec, sky_sat = sats[sat_idx[i]]
        moment = moment_of(sky_sat, offsets_s[i])
        jd, fr = julian_date(moment)
        _, r_teme, _ = satrec.sgp4(jd, fr)  # F1
        ours[i] = is_sunlit(r_teme, sun_position_teme(jd, fr))
        ref[i] = sky_sat.at(ts.from_datetime(moment)).is_sunlit(eph)
    mismatch = (ours != ref).astype(float) * 100
    # Requirement: agreement ≥ 99 % ⇒ share of disagreeing moments ≤ 1 %. The per-case error is 0 or
    # 100, so "max" would always read 100; report the share instead (a single aggregated number).
    share = float(mismatch.mean())
    row = check("shadow", "Освітленість (тінь Землі)", "F7, F9", 1.0, "%", [share])
    row["n"] = N
    return [row]


def check_beta(ts, eph, sats):  # tests/astro/test_magnitude.py
    rng = np.random.default_rng(11)
    sat_idx = rng.integers(0, len(sats), N)
    offsets_s = rng.uniform(-3 * 86400, 3 * 86400, N)
    lat = np.arcsin(rng.uniform(-1.0, 1.0, N))
    lon = rng.uniform(-np.pi, np.pi, N)
    earth, sun = eph["earth"], eph["sun"]
    errs = np.empty(N)
    for i in range(N):
        satrec, sky_sat = sats[sat_idx[i]]
        moment = moment_of(sky_sat, offsets_s[i])
        jd, fr = julian_date(moment)
        _, r_teme, _ = satrec.sgp4(jd, fr)
        theta = gmst82(jd, fr)
        ours = phase_angle(
            teme_to_ecef(r_teme, theta),
            geodetic_to_ecef(lat[i], lon[i]),
            teme_to_ecef(sun_position_teme(jd, fr), theta),
        )
        t = ts.from_datetime(moment)
        site = wgs84.latlon(np.degrees(lat[i]), np.degrees(lon[i]))
        ref = phase_angle(
            sky_sat.at(t).position.km, site.at(t).position.km, (sun - earth).at(t).position.km
        )
        errs[i] = np.degrees(abs(ours - ref))
    return [check("beta", "Фазовий кут β", "F11", 0.05, "°", errs)]


def check_stars(ts, eph):  # tests/astro/test_stars.py
    rng = np.random.default_rng(12)
    start, _ = julian_date(datetime(2020, 1, 1, tzinfo=UTC))
    end, _ = julian_date(datetime(2031, 1, 1, tzinfo=UTC))
    errors = []
    for _ in range(200):
        jd = rng.uniform(start, end)
        lat = np.degrees(np.arcsin(rng.uniform(-1, 1)))
        lon = rng.uniform(-180, 180)
        ra = rng.uniform(0, 360, 5)
        dec = np.degrees(np.arcsin(rng.uniform(-1, 1, 5)))
        observer = eph["earth"] + wgs84.latlon(lat, lon)
        star = Star(ra_hours=ra / 15.0, dec_degrees=dec)
        alt, az, _ = observer.at(ts.ut1_jd(jd)).observe(star).apparent().altaz()
        ours_az, ours_el = star_look_angles(
            np.radians(ra), np.radians(dec), jd, 0.0, np.radians(lat), np.radians(lon)
        )
        errors.append(
            separation_deg(altaz_to_vec(ours_az, ours_el), altaz_to_vec(az.radians, alt.radians))
        )
    return [check("stars", "Зорі: Az/El (з прецесією)", "F12", 0.05, "°", np.concatenate(errors))]


def main() -> None:
    ts = load.timescale(delta_t=DELTA_T_UT1_EQ_UTC)
    EPHEMERIS_DIR.mkdir(parents=True, exist_ok=True)
    eph = Loader(str(EPHEMERIS_DIR), verbose=False)("de421.bsp")
    records = json.loads(FIXTURE.read_text())
    sats = load_sats(ts, records)

    checks = []
    for part in (
        check_satellite_az_el(ts, sats),
        check_passes(ts, records),
        check_sun(ts, eph),
        check_shadow(ts, eph, sats),
        check_beta(ts, eph, sats),
        check_stars(ts, eph),
    ):
        checks.extend(part)

    doc = {
        "generated_at": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "skyfield_version": skyfield.__version__,
        "reference": "Skyfield, JPL DE421, WGS84",
        "checks": checks,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for c in checks:
        print(f"{c['name']:<36} max {c['max']:<10} / {c['requirement']} {c['unit']}  n={c['n']}")
    print(f"written {OUT}", file=sys.stderr)


if __name__ == "__main__":
    main()
