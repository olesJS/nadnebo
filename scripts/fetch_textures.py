"""Download NASA Earth textures for the globe (SPEC §4, one-time download).

    make textures

Writes into frontend/public/textures/:
- earth-day.jpg — Blue Marble Next Generation with topography and bathymetry, December 2004.
- earth-night.jpg — Black Marble 2016 (VIIRS night lights, 3 km).
Both are equirectangular, resized to 4096×2048 (power-of-two width for WebGL mipmaps).

Imagery: NASA Earth Observatory (public domain, credit required — see README).
Runs in the backend container (Python 3.12 + httpx; Pillow is added for this run only by
`uv run --with pillow`); takes the output directory
as the only argument.
"""

import io
import sys
from pathlib import Path

import httpx
from PIL import Image

ASSETS = "https://assets.science.nasa.gov/content/dam/science/esd/eo/images"
SOURCES = {
    "earth-day.jpg": (
        f"{ASSETS}/bmng/bmng-topography-bathymetry/december/world.topo.bathy.200412.3x5400x2700.jpg"
    ),
    "earth-night.jpg": f"{ASSETS}/imagerecords/144000/144898/BlackMarble_2016_3km.jpg",
}
SIZE = (4096, 2048)
QUALITY = 85
HEADERS = {"User-Agent": "NadNebo-coursework/0.1"}

# The night source is 13500×6750 (91 Mpx), above Pillow's decompression-bomb guard;
# the URLs are fixed and trusted.
Image.MAX_IMAGE_PIXELS = None


def fetch(url: str) -> bytes:
    response = httpx.get(url, headers=HEADERS, timeout=120.0, follow_redirects=True)
    response.raise_for_status()
    return response.content


def convert(data: bytes, out: Path) -> None:
    with Image.open(io.BytesIO(data)) as image:
        resized = image.convert("RGB").resize(SIZE, Image.Resampling.LANCZOS)
    resized.save(out, "JPEG", quality=QUALITY, optimize=True, progressive=True)


def main() -> None:
    out_dir = Path(sys.argv[1])
    out_dir.mkdir(parents=True, exist_ok=True)
    for name, url in SOURCES.items():
        print(f"{name} <- {url}")
        out = out_dir / name
        convert(fetch(url), out)
        print(f"  {out.stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
