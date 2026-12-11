"""Uploaded photos (SPEC §3 М7): check the content, re-encode, store under a random name.

The file name and the declared content type are never trusted: the format is taken from
the bytes, and only a freshly encoded image reaches the disk (no EXIF, no GPS position).
"""

import uuid
import warnings
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageOps

from app.config import get_settings
from app.core.errors import ApiError

MAX_BYTES = 8 * 1024 * 1024
MAX_SIDE = 2000
MAX_PIXELS = 60_000_000  # a small file can declare a huge image (decompression bomb)

# Pillow format -> (mime type, file extension)
FORMATS = {
    "JPEG": ("image/jpeg", ".jpg"),
    "PNG": ("image/png", ".png"),
    "WEBP": ("image/webp", ".webp"),
}


@dataclass(frozen=True)
class StoredPhoto:
    file_name: str
    mime: str
    size_bytes: int
    width: int
    height: int


def _unsupported() -> ApiError:
    return ApiError(415, "unsupported_image", "Потрібне зображення JPEG, PNG або WebP")


def _encode(data: bytes) -> tuple[bytes, str, int, int]:
    """Decode the upload and encode it anew; returns (bytes, format, width, height)."""
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", Image.DecompressionBombWarning)
            image = Image.open(BytesIO(data), formats=list(FORMATS))
        # Many cameras write MPO: a JPEG with extra frames; only the first one is kept.
        image_format = "JPEG" if image.format == "MPO" else image.format
        if image.width * image.height > MAX_PIXELS:
            raise ApiError(413, "image_too_large", "Зображення має забагато пікселів")
        image.load()
        icc_profile = image.info.get("icc_profile") if image.mode != "CMYK" else None
        image = ImageOps.exif_transpose(image)  # apply rotation before EXIF is dropped
        has_alpha = image.has_transparency_data and image_format != "JPEG"
        image = image.convert("RGBA" if has_alpha else "RGB")
        image.info = {}  # EXIF, comments and other metadata must not survive
        image.thumbnail((MAX_SIDE, MAX_SIDE), Image.Resampling.LANCZOS)
        out = BytesIO()
        options: dict = {"icc_profile": icc_profile} if icc_profile else {}
        if image_format != "PNG":
            options["quality"] = 85
        image.save(out, format=image_format, **options)
    except Image.DecompressionBombError as exc:
        raise ApiError(413, "image_too_large", "Зображення має забагато пікселів") from exc
    except (OSError, SyntaxError, ValueError) as exc:  # not an image, or a broken one
        raise _unsupported() from exc
    return out.getvalue(), image_format, image.width, image.height


def media_path(file_name: str) -> Path:
    return Path(get_settings().media_dir) / file_name


def store(data: bytes) -> StoredPhoto:
    if len(data) > MAX_BYTES:
        raise ApiError(413, "file_too_large", "Файл більший за 8 МБ")
    encoded, image_format, width, height = _encode(data)
    mime, extension = FORMATS[image_format]
    file_name = f"{uuid.uuid4().hex}{extension}"
    path = media_path(file_name)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(encoded)
    return StoredPhoto(file_name, mime, len(encoded), width, height)


def remove(file_names: list[str]) -> None:
    for file_name in file_names:
        media_path(file_name).unlink(missing_ok=True)
