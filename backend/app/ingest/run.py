"""Manual import (see `make import`):
`python -m app.ingest.run celestrak [group ...]` or `python -m app.ingest.run open-meteo`.
"""

import sys

from app.db import SessionLocal
from app.ingest import open_meteo
from app.ingest.celestrak import import_all


def main(argv: list[str]) -> int:
    if not argv or argv[0] not in ("celestrak", open_meteo.SOURCE):
        print("usage: python -m app.ingest.run celestrak [group_code ...] | open-meteo")
        return 2
    with SessionLocal() as db:
        if argv[0] == open_meteo.SOURCE:
            runs = open_meteo.import_forecasts(db)
        else:
            runs = import_all(db, group_codes=argv[1:] or None)
    for run in runs:
        print(
            f"{run.source}: {run.status.value} in={run.records_in} "
            f"upserted={run.records_upserted} http={run.http_status} {run.error or ''}"
        )
    return 1 if any(r.status.value == "error" for r in runs) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
