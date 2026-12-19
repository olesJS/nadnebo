from datetime import UTC, datetime, timedelta

import pytest
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import Connection, Engine, inspect, text
from sqlalchemy.exc import IntegrityError

from app.models import Base

T0 = datetime(2026, 12, 9, 18, 0, tzinfo=UTC)


def test_all_19_tables_exist(engine: Engine) -> None:
    tables = set(inspect(engine).get_table_names()) - {"alembic_version"}
    assert tables == set(Base.metadata.tables)
    assert len(tables) == 19


def test_models_match_migration(engine: Engine) -> None:
    with engine.connect() as connection:
        diff = compare_metadata(MigrationContext.configure(connection), Base.metadata)
    assert diff == []


def test_extensions_installed(conn: Connection) -> None:
    names = set(conn.scalars(text("SELECT extname FROM pg_extension")))
    assert {"citext", "btree_gist"} <= names


def test_seed_groups_and_model_settings(conn: Connection) -> None:
    groups = dict(conn.execute(text("SELECT code, celestrak_group FROM satellite_groups")).all())
    assert groups == {
        "stations": "stations",
        "visual": "visual",
        "gnss": "gnss",
        "science": "science",
    }
    settings = {k: float(v) for k, v in conn.execute(text("SELECT key, value FROM model_settings"))}
    assert settings == {"k_h": 0.5, "k_m": 0.6, "k_l": 12.0, "t_ref_hours": 6.0}


# --- helpers -----------------------------------------------------------------


def add_user(conn: Connection, email: str = "a@example.com") -> int:
    return conn.scalar(
        text(
            "INSERT INTO users (email, password_hash, display_name) "
            "VALUES (:e, 'x', 'Tester') RETURNING id"
        ),
        {"e": email},
    )


def add_location(conn: Connection, user_id: int, lat: float, lon: float, bortle: int = 4) -> str:
    return conn.scalar(
        text(
            "INSERT INTO locations (user_id, name, lat, lon, bortle) "
            "VALUES (:u, 'Home', :lat, :lon, :b) RETURNING grid_cell"
        ),
        {"u": user_id, "lat": lat, "lon": lon, "b": bortle},
    )


def add_gear(conn: Connection, user_id: int) -> int:
    club_id = conn.scalar(
        text("INSERT INTO clubs (name, created_by) VALUES ('Club', :u) RETURNING id"),
        {"u": user_id},
    )
    return conn.scalar(
        text("INSERT INTO club_gear (club_id, name) VALUES (:c, 'Dobson 8') RETURNING id"),
        {"c": club_id},
    )


def book(conn: Connection, gear_id: int, user_id: int, start_h: int, end_h: int, status: str):
    conn.execute(
        text(
            "INSERT INTO gear_bookings (gear_id, user_id, period, status) "
            "VALUES (:g, :u, tstzrange(:s, :e, '[)'), CAST(:st AS booking_status))"
        ),
        {
            "g": gear_id,
            "u": user_id,
            "s": T0 + timedelta(hours=start_h),
            "e": T0 + timedelta(hours=end_h),
            "st": status,
        },
    )


def assert_rejected(conn: Connection, fn, *args) -> None:
    savepoint = conn.begin_nested()
    with pytest.raises(IntegrityError):
        fn(conn, *args)
    savepoint.rollback()


# --- constraints -------------------------------------------------------------


@pytest.mark.parametrize(
    ("lat", "lon", "cell"),
    [
        (49.83121, 24.02547, "49.8:24.0"),
        (49.85, 24.05, "49.9:24.1"),  # numeric rounds half away from zero
        (-33.86882, 151.20929, "-33.9:151.2"),
        (-0.04, -0.04, "0.0:0.0"),
    ],
)
def test_location_grid_cell_is_generated(conn: Connection, lat, lon, cell) -> None:
    assert add_location(conn, add_user(conn), lat, lon) == cell


def test_location_checks(conn: Connection) -> None:
    user_id = add_user(conn)
    assert_rejected(conn, add_location, user_id, 91, 0)
    assert_rejected(conn, add_location, user_id, 0, -181)
    assert_rejected(conn, add_location, user_id, 0, 0, 0)
    assert_rejected(conn, add_location, user_id, 0, 0, 10)


def test_email_is_case_insensitive_unique(conn: Connection) -> None:
    add_user(conn, "Star@Example.com")
    assert_rejected(conn, add_user, "star@example.com")


def test_gear_booking_overlap_is_rejected_by_db(conn: Connection) -> None:
    user_id = add_user(conn)
    gear_id = add_gear(conn, user_id)
    book(conn, gear_id, user_id, 0, 4, "confirmed")

    assert_rejected(conn, book, gear_id, user_id, 3, 5, "requested")  # overlaps
    assert_rejected(conn, book, gear_id, user_id, 1, 2, "confirmed")  # inside

    book(conn, gear_id, user_id, 4, 6, "requested")  # [s, e) touching is not an overlap
    book(conn, gear_id, user_id, 1, 3, "cancelled")  # inactive bookings are ignored
    book(conn, gear_id, user_id, 1, 3, "returned")
    book(conn, add_gear_second(conn, user_id), user_id, 0, 4, "confirmed")  # other gear


def add_gear_second(conn: Connection, user_id: int) -> int:
    club_id = conn.scalar(text("SELECT id FROM clubs LIMIT 1"))
    return conn.scalar(
        text("INSERT INTO club_gear (club_id, name) VALUES (:c, 'Refractor') RETURNING id"),
        {"c": club_id},
    )


def test_gear_booking_period_must_be_bounded(conn: Connection) -> None:
    user_id = add_user(conn)
    gear_id = add_gear(conn, user_id)

    def unbounded(c: Connection) -> None:
        c.execute(
            text(
                "INSERT INTO gear_bookings (gear_id, user_id, period) "
                "VALUES (:g, :u, tstzrange(now(), NULL))"
            ),
            {"g": gear_id, "u": user_id},
        )

    assert_rejected(conn, unbounded)


def test_event_checks(conn: Connection) -> None:
    user_id = add_user(conn)
    club_id = conn.scalar(
        text("INSERT INTO clubs (name, created_by) VALUES ('C', :u) RETURNING id"), {"u": user_id}
    )

    def event(c: Connection, hours: int, capacity: int) -> None:
        c.execute(
            text(
                "INSERT INTO events (club_id, title, starts_at, ends_at, place_name, lat, lon, "
                "capacity, created_by) VALUES (:c, 'Night', :s, :e, 'Field', 49.8, 24.0, :cap, :u)"
            ),
            {
                "c": club_id,
                "s": T0,
                "e": T0 + timedelta(hours=hours),
                "cap": capacity,
                "u": user_id,
            },
        )

    event(conn, 3, 10)
    assert_rejected(conn, event, 0, 10)
    assert_rejected(conn, event, 3, 0)


def test_observation_checks(conn: Connection) -> None:
    user_id = add_user(conn)

    def observation(c: Connection, object_text: str | None, rating: int) -> None:
        c.execute(
            text(
                "INSERT INTO observations (user_id, object_text, observed_at, rating) "
                "VALUES (:u, :o, :t, :r)"
            ),
            {"u": user_id, "o": object_text, "t": T0, "r": rating},
        )

    observation(conn, "Comet", 5)
    assert_rejected(conn, observation, None, 3)
    assert_rejected(conn, observation, "Comet", 6)
