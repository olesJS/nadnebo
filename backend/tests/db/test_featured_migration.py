"""Migration d5e2a9c7f310: six well-known satellites are featured, now and when imported later."""

import importlib.util
from pathlib import Path
from types import ModuleType

from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import Connection, text

VERSIONS = Path(__file__).resolve().parents[2] / "alembic" / "versions"


def migration() -> ModuleType:
    path = next(VERSIONS.glob("*_d5e2a9c7f310_*.py"))
    spec = importlib.util.spec_from_file_location("featured_migration", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def add(conn: Connection, norad: int, featured: bool = False) -> None:
    conn.execute(
        text("INSERT INTO satellites (norad_id, name, is_featured) VALUES (:n, :name, :f)"),
        {"n": norad, "name": f"SAT {norad}", "f": featured},
    )


def featured(conn: Connection, norad: int) -> bool:
    return conn.execute(
        text("SELECT is_featured FROM satellites WHERE norad_id = :n"), {"n": norad}
    ).scalar_one()


def run(conn: Connection, step: str) -> None:
    """Runs the migration's upgrade or downgrade inside the test transaction (DDL included)."""
    with Operations.context(MigrationContext.configure(conn)):
        getattr(migration(), step)()


def test_the_six_are_featured_on_insert_others_are_not(conn: Connection) -> None:
    add(conn, 25544)  # the importer never writes the flag: false by default
    add(conn, 16908, featured=False)
    add(conn, 99001)
    assert (featured(conn, 25544), featured(conn, 16908), featured(conn, 99001)) == (
        True,
        True,
        False,
    )


def test_downgrade_clears_only_the_six_and_upgrade_restores_them(conn: Connection) -> None:
    add(conn, 25544)
    add(conn, 99001, featured=True)  # flagged by an admin: not the migration's business

    run(conn, "downgrade")
    assert (featured(conn, 25544), featured(conn, 99001)) == (False, True)
    add(conn, 48274)  # no trigger any more
    assert featured(conn, 48274) is False

    run(conn, "upgrade")
    assert (featured(conn, 25544), featured(conn, 48274), featured(conn, 99001)) == (
        True,
        True,
        True,
    )
    add(conn, 20580)
    assert featured(conn, 20580) is True
