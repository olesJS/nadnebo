"""Standard magnitudes (F11 m_std) for well-known objects.

Values: Mike McCants, Quicksat intrinsic magnitude file `quicksat.mag` (qsmag.zip,
mmccants.org, version of 2026-09-14): magnitude at 1000 km range, 50 % illuminated.
Applied only where `std_magnitude` is empty, so edits made later are kept.

Run: `python -m app.ingest.std_magnitude` (also applied on every CelesTrak import).
"""

from decimal import Decimal

from sqlalchemy import update
from sqlalchemy.orm import Session

from app.models import Satellite

SOURCE = "McCants quicksat.mag (2026-09-14)"

# norad_id: (m_std, object name in quicksat.mag)
STD_MAGNITUDES: dict[int, tuple[str, str]] = {
    25544: ("-2.5", "ISS"),
    20580: ("1.5", "HST"),
    25994: ("2.0", "Terra"),
    27386: ("3.0", "EnviSat"),
    27424: ("4.0", "AQUA"),
    16908: ("3.5", "EGP (Ajisai)"),
    3669: ("7.5", "ISIS 1"),
    27597: ("2.0", "ADEOS 2"),
    25860: ("3.0", "Okean O"),
    31792: ("2.5", "Cosmos 2428"),
    22285: ("2.0", "Cosmos 2227 Rk"),
    25407: ("2.0", "Cosmos 2360 Rk"),
    23705: ("2.0", "Cosmos 2322 Rk"),
    22220: ("2.0", "Cosmos 2219 Rk"),
    24298: ("2.0", "Cosmos 2333 Rk"),
    26070: ("2.0", "Cosmos 2369 Rk"),
    23088: ("2.0", "Cosmos 2278 Rk"),
    19650: ("2.0", "Cosmos 1980 Rk"),
    28353: ("2.0", "Cosmos 2406 Rk"),
    20625: ("2.0", "Cosmos 2082 Rk"),
    22566: ("2.0", "Cosmos 2237 Rk"),
    25400: ("2.0", "Resurs 1-4 Rk"),
    28932: ("3.0", "ALOS H2A Rk"),
    38341: ("2.5", "GCOM W1 Rk"),
    25732: ("3.5", "Fengyun 1C Rk"),
    6155: ("3.5", "OAO 3 Rk"),
    13068: ("3.5", "Cosmos 1340 Rk"),
}


def apply_std_magnitudes(db: Session) -> int:
    """Fill empty `std_magnitude` of known satellites. Returns rows updated (not committed)."""
    updated = 0
    for norad_id, (mag, _name) in STD_MAGNITUDES.items():
        result = db.execute(
            update(Satellite)
            .where(
                Satellite.norad_id == norad_id,
                Satellite.std_magnitude.is_(None),
                Satellite.std_mag_source.is_(None),  # a source without a value: cleared by hand
            )
            .values(std_magnitude=Decimal(mag), std_mag_source=SOURCE)
        )
        updated += result.rowcount
    return updated


def main() -> None:
    from app.db import SessionLocal

    with SessionLocal() as db:
        updated = apply_std_magnitudes(db)
        db.commit()
    print(f"std_magnitude: {updated} satellites updated")


if __name__ == "__main__":
    main()
