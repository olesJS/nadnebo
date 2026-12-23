"""Open-Meteo importer (SPEC §4): hourly cloud cover for grid cells that hold a location."""

import time
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import ImportRun, Location, WeatherForecast
from app.models.enums import ImportStatus
from app.services.passes import cell_center

SOURCE = "open-meteo"
# The job runs every 3 h; this only stops restarts and manual runs from repeating requests.
MIN_INTERVAL = timedelta(hours=1)
MAX_ATTEMPTS = 3
RETRY_DELAYS = (5.0, 15.0)  # seconds to wait before the 2nd and 3rd attempt
TIMEOUT_SECONDS = 30.0
# One day more than the nights shown (services.night.NIGHTS): the last night ends the next morning.
FORECAST_DAYS = 8

# Open-Meteo hourly variable -> weather_forecasts column
VARIABLES = {
    "cloud_cover": "cloud_total",
    "cloud_cover_low": "cloud_low",
    "cloud_cover_mid": "cloud_mid",
    "cloud_cover_high": "cloud_high",
}


class ForecastError(ValueError):
    """A response that cannot be read as an hourly forecast."""


def source_name(cell: str) -> str:
    return f"{SOURCE}:{cell}"


def parse_forecast(payload: Any) -> list[dict[str, Any]]:
    """Turn the parallel `hourly` arrays into one row per hour; times become aware UTC."""
    try:
        hourly = payload["hourly"]
        times = hourly["time"]
        columns = {column: hourly[name] for name, column in VARIABLES.items()}
        if any(len(values) != len(times) for values in columns.values()):
            raise ForecastError("hourly arrays differ in length")
        rows = []
        for i, stamp in enumerate(times):
            row: dict[str, Any] = {
                # requested with timezone=UTC; the strings carry no suffix
                "forecast_at": datetime.fromisoformat(stamp).replace(tzinfo=UTC)
            }
            for column, values in columns.items():
                row[column] = None if values[i] is None else round(values[i])
            rows.append(row)
    except (KeyError, TypeError, ValueError) as exc:
        raise ForecastError(f"bad forecast response: {exc}") from exc
    if not rows:
        raise ForecastError("forecast has no hours")
    return rows


def _recently_fetched(db: Session, cell: str, now: datetime) -> bool:
    last_ok = db.scalar(
        select(func.max(ImportRun.started_at)).where(
            ImportRun.source == source_name(cell), ImportRun.status == ImportStatus.ok
        )
    )
    return last_ok is not None and now - last_ok < MIN_INTERVAL


def _fetch(
    client: httpx.Client, cell: str, sleep: Callable[[float], None]
) -> tuple[int | None, str | None, Any]:
    """GET the forecast; only HTTP 200 is success. Returns (http_status, error, json)."""
    lat, lon = cell_center(cell)
    params = {
        "latitude": lat,
        "longitude": lon,
        "hourly": ",".join(VARIABLES),
        "forecast_days": FORECAST_DAYS,
        "timezone": "UTC",
    }
    status: int | None = None
    error: str | None = None
    for attempt in range(MAX_ATTEMPTS):
        if attempt:
            sleep(RETRY_DELAYS[attempt - 1])
        try:
            resp = client.get(get_settings().open_meteo_base_url, params=params)
        except httpx.HTTPError as exc:
            status, error = None, f"request failed: {exc!r}"
            continue
        status = resp.status_code
        if status != 200:
            error = f"HTTP {status}"
            continue
        try:
            return status, None, resp.json()
        except ValueError:
            return status, "response is not valid JSON", None
    return status, error, None


def _store(db: Session, cell: str, rows: list[dict[str, Any]], now: datetime) -> int:
    """Insert or overwrite the hours of one cell: a newer forecast replaces an older one."""
    stmt = insert(WeatherForecast).values(
        [{**row, "grid_cell": cell, "fetched_at": now} for row in rows]
    )
    updated = (*VARIABLES.values(), "fetched_at")
    db.execute(
        stmt.on_conflict_do_update(
            index_elements=[WeatherForecast.grid_cell, WeatherForecast.forecast_at],
            set_={column: stmt.excluded[column] for column in updated},
        )
    )
    return len(rows)


def import_cell(
    db: Session,
    cell: str,
    client: httpx.Client,
    *,
    now: datetime | None = None,
    sleep: Callable[[float], None] = time.sleep,
) -> ImportRun:
    """Import the forecast of one cell and record the outcome in `import_runs` (committed)."""
    now = now or datetime.now(UTC)
    run = ImportRun(source=source_name(cell), started_at=now, status=ImportStatus.skipped)

    if _recently_fetched(db, cell, now):
        run.finished_at = now
        run.error = "last successful request was less than 1 hour ago"
    else:
        run.http_status, error, payload = _fetch(client, cell, sleep)
        if error is None:
            try:
                rows = parse_forecast(payload)
                run.records_in = len(rows)
                run.records_upserted = _store(db, cell, rows, now)
            except ForecastError as exc:
                error = str(exc)
        run.status = ImportStatus.ok if error is None else ImportStatus.error
        run.error = error
        run.finished_at = datetime.now(UTC)
    db.add(run)
    db.commit()
    return run


def make_client() -> httpx.Client:
    headers = {"User-Agent": get_settings().http_user_agent}
    return httpx.Client(timeout=TIMEOUT_SECONDS, headers=headers)


def import_forecasts(db: Session) -> list[ImportRun]:
    """Import every cell that holds a location, one request per cell."""
    cells = db.scalars(select(Location.grid_cell).distinct().order_by(Location.grid_cell)).all()
    with make_client() as client:
        return [import_cell(db, cell, client) for cell in cells]
