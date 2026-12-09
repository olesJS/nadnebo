"""Build the static sky catalogue for the frontend (SPEC §4, one-time download).

    make sky-data

Writes into frontend/public/data/:
- stars.json — HYG Database v4.1 stars with mag ≤ 4.0 (the Sun excluded):
  ra, dec in degrees (J2000), V magnitude, proper name or null; sorted by magnitude.
- constellations.json — d3-celestial constellation stick figures: IAU id, rank
  (1 = most prominent), polylines of [ra, dec] in degrees (J2000), ra in [0, 360).

Sources are pinned to commits so the output is reproducible. Runs in the backend container
(Python 3.12 + httpx); takes the output directory as the only argument.
"""

import csv
import io
import json
import sys
from pathlib import Path

import httpx

HYG_URL = (
    "https://raw.githubusercontent.com/astronexus/HYG-Database/"
    "3bf37f4b2d5460e1278286320d1d62fab9b493c1/hyg/CURRENT/hygdata_v41.csv"
)
LINES_URL = (
    "https://raw.githubusercontent.com/ofrohn/d3-celestial/"
    "d2e20e104b86429d90ac8227a5b021262b45d75a/data/constellations.lines.json"
)
MAG_LIMIT = 4.0
HEADERS = {"User-Agent": "NadNebo-coursework/0.1"}


def fetch(url: str) -> str:
    response = httpx.get(url, headers=HEADERS, timeout=30.0, follow_redirects=True)
    response.raise_for_status()
    return response.text


def build_stars(text: str) -> dict:
    stars = []
    for row in csv.DictReader(io.StringIO(text)):
        if row["id"] == "0" or not row["mag"]:  # id 0 is the Sun
            continue
        mag = float(row["mag"])
        if mag > MAG_LIMIT:
            continue
        stars.append(
            {
                "ra": round(float(row["ra"]) * 15.0, 4),  # hours → degrees
                "dec": round(float(row["dec"]), 4),
                "mag": round(mag, 2),
                "name": row["proper"] or None,
            }
        )
    stars.sort(key=lambda s: s["mag"])
    return {
        "source": "HYG Database v4.1 (CC BY-SA 4.0), https://github.com/astronexus/HYG-Database",
        "epoch": "J2000",
        "mag_limit": MAG_LIMIT,
        "stars": stars,
    }


def build_constellations(text: str) -> dict:
    features = json.loads(text)["features"]
    constellations = [
        {
            "id": f["id"],
            "rank": int(f["properties"]["rank"]),
            "lines": [
                [[round(lon % 360.0, 4), round(lat, 4)] for lon, lat in line]
                for line in f["geometry"]["coordinates"]
            ],
        }
        for f in features
    ]
    constellations.sort(key=lambda c: c["id"])
    return {
        "source": "d3-celestial (BSD-3-Clause), https://github.com/ofrohn/d3-celestial",
        "epoch": "J2000",
        "constellations": constellations,
    }


def write(path: Path, data: dict) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n")


def main() -> None:
    out = Path(sys.argv[1] if len(sys.argv) > 1 else "frontend/public/data")
    out.mkdir(parents=True, exist_ok=True)
    stars = build_stars(fetch(HYG_URL))
    write(out / "stars.json", stars)
    constellations = build_constellations(fetch(LINES_URL))
    write(out / "constellations.json", constellations)
    named = sum(1 for s in stars["stars"] if s["name"])
    print(f"stars.json: {len(stars['stars'])} stars ({named} named)")
    print(f"constellations.json: {len(constellations['constellations'])} constellations")


if __name__ == "__main__":
    main()
