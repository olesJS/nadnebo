"""Manual import: `python -m app.ingest.run celestrak [group ...]` (see `make import`)."""

import sys

from app.db import SessionLocal
from app.ingest.celestrak import import_all


def main(argv: list[str]) -> int:
    if not argv or argv[0] != "celestrak":
        print("usage: python -m app.ingest.run celestrak [group_code ...]")
        return 2
    with SessionLocal() as db:
        runs = import_all(db, group_codes=argv[1:] or None)
    for run in runs:
        print(
            f"{run.source}: {run.status.value} in={run.records_in} "
            f"new_epochs={run.records_upserted} http={run.http_status} {run.error or ''}"
        )
    return 1 if any(r.status.value == "error" for r in runs) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
