from datetime import UTC, datetime, timedelta
from io import BytesIO
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import Observation, Satellite
from app.models.enums import ModerationStatus, UserRole
from app.services import photos
from tests.api.test_auth import make_user
from tests.api.test_clubs import sign_in

URL = "/api/v1/observations"
SEEN = (datetime.now(UTC) - timedelta(hours=3)).isoformat()
RECORD = {"object_text": "Юпітер", "observed_at": SEEN, "rating": 4, "notes": "Чітко видно"}


@pytest.fixture(autouse=True)
def media(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setattr(get_settings(), "media_dir", str(tmp_path))
    return tmp_path


def image_bytes(fmt: str = "JPEG", size: tuple[int, int] = (64, 48), **save) -> bytes:
    out = BytesIO()
    Image.new("RGB", size, (20, 30, 60)).save(out, format=fmt, **save)
    return out.getvalue()


def create(api: TestClient, db: Session, email: str, **fields) -> dict:
    sign_in(api, db, email)
    response = api.post(URL, json={**RECORD, **fields})
    assert response.status_code == 201, response.json()
    return response.json()


def upload(api: TestClient, observation_id: int, data: bytes, name: str = "photo.jpg"):
    return api.post(f"{URL}/{observation_id}/photos", files={"file": (name, data, "image/jpeg")})


def approve(db: Session, observation_id: int) -> None:
    db.get_one(Observation, observation_id).moderation_status = ModerationStatus.approved
    db.commit()


def feed(api: TestClient) -> list[int]:
    return [o["id"] for o in api.get(f"{URL}/public").json()["items"]]


def test_crud_of_own_records(api: TestClient, db: Session) -> None:
    db.add(Satellite(norad_id=25544, name="ISS (ZARYA)"))
    db.commit()
    record = create(api, db, "a@example.com", norad_id=25544, object_text=None)
    assert record["satellite_name"] == "ISS (ZARYA)"
    assert (record["visibility"], record["moderation_status"]) == ("private", "none")

    changed = api.put(f"{URL}/{record['id']}", json={**RECORD, "rating": 5})
    assert changed.json()["rating"] == 5
    assert changed.json()["norad_id"] is None
    assert [o["id"] for o in api.get(URL).json()] == [record["id"]]

    assert api.delete(f"{URL}/{record['id']}").status_code == 204
    assert api.get(URL).json() == []


@pytest.mark.parametrize(
    "fields",
    [
        {"object_text": "  "},
        {"rating": 6},
        {"observed_at": "2020-01-01T20:00:00"},
        {"observed_at": (datetime.now(UTC) + timedelta(days=1)).isoformat()},
        {"norad_id": 99999},
        {"location_id": 12345},
    ],
)
def test_invalid_records_are_rejected(api: TestClient, db: Session, fields: dict) -> None:
    sign_in(api, db, "a@example.com")
    assert api.post(URL, json={**RECORD, **fields}).status_code == 422


def test_foreign_location_is_rejected(api: TestClient, db: Session) -> None:
    sign_in(api, db, "a@example.com")
    place = {"name": "Дім", "lat": 49.84, "lon": 24.03, "elevation_m": 300, "bortle": 6}
    location_id = api.post("/api/v1/me/locations", json=place).json()["id"]
    record = create(api, db, "a@example.com", location_id=location_id)
    assert record["location_name"] == "Дім"

    sign_in(api, db, "b@example.com")
    assert api.post(URL, json={**RECORD, "location_id": location_id}).status_code == 422


def test_private_record_is_invisible_to_others(api: TestClient, db: Session) -> None:
    record = create(api, db, "a@example.com")
    photo = upload(api, record["id"], image_bytes()).json()["photos"][0]
    assert api.get(photo["url"]).status_code == 200

    make_user(db, "admin@example.com", UserRole.admin)
    for email in ("b@example.com", "admin@example.com"):
        sign_in(api, db, email)
        assert api.get(f"{URL}/{record['id']}").status_code == 404
        assert api.put(f"{URL}/{record['id']}", json=RECORD).status_code == 404
        assert api.delete(f"{URL}/{record['id']}").status_code == 404
        assert upload(api, record["id"], image_bytes()).status_code == 404
        assert api.delete(f"{URL}/{record['id']}/photos/{photo['id']}").status_code == 404
        assert api.get(photo["url"]).status_code == 404
        assert api.get(URL).json() == []
        assert feed(api) == []

    api.cookies.clear()
    assert api.get(photo["url"]).status_code == 404
    assert api.get(URL).status_code == 401
    assert feed(api) == []


def test_public_feed_shows_only_approved(api: TestClient, db: Session) -> None:
    record = create(api, db, "a@example.com", visibility="public")
    assert record["moderation_status"] == "pending"
    photo = upload(api, record["id"], image_bytes()).json()["photos"][0]

    api.cookies.clear()
    assert feed(api) == []
    assert api.get(photo["url"]).status_code == 404
    make_user(db, "admin@example.com", UserRole.admin)
    sign_in(api, db, "admin@example.com")
    assert api.get(photo["url"]).status_code == 200  # the moderator must see it

    approve(db, record["id"])
    api.cookies.clear()
    body = api.get(f"{URL}/public").json()
    assert body["total"] == 1
    item = body["items"][0]
    assert (item["id"], item["author"]) == (record["id"], "a")
    assert not {"location_id", "visibility", "moderation_status", "reject_reason"} & item.keys()
    assert api.get(photo["url"]).status_code == 200


def test_changes_to_an_approved_record_need_new_approval(api: TestClient, db: Session) -> None:
    record = create(api, db, "a@example.com", visibility="public")
    url = f"{URL}/{record['id']}"
    body = {**RECORD, "visibility": "public"}

    approve(db, record["id"])
    assert api.put(url, json=body).json()["moderation_status"] == "approved"  # nothing changed
    edited = api.put(url, json={**body, "notes": "Інший текст"})
    assert edited.json()["moderation_status"] == "pending"

    approve(db, record["id"])
    assert upload(api, record["id"], image_bytes()).json()["moderation_status"] == "pending"

    approve(db, record["id"])
    assert api.put(url, json=RECORD).json()["moderation_status"] == "none"
    assert feed(api) == []


@pytest.mark.parametrize(
    "data",
    [b"<?php echo 1; ?>", image_bytes("GIF"), image_bytes("BMP"), image_bytes()[:100], b""],
    ids=["script", "gif", "bmp", "truncated", "empty"],
)
def test_fake_extension_is_rejected(api: TestClient, db: Session, media: Path, data: bytes) -> None:
    record = create(api, db, "a@example.com")
    response = upload(api, record["id"], data, "photo.jpg")
    assert response.status_code == 415
    assert response.json()["code"] == "unsupported_image"
    assert list(media.iterdir()) == []


def test_photo_is_reencoded_resized_and_renamed(api: TestClient, db: Session, media: Path) -> None:
    exif = Image.Exif()
    exif[0x0112] = 6  # orientation: rotate 90 degrees
    exif[0x010F] = "SecretCamera"
    record = create(api, db, "a@example.com")
    data = image_bytes(size=(3000, 1500), exif=exif)
    response = upload(api, record["id"], data, "../../etc/my photo.png")
    assert response.status_code == 201
    photo = response.json()["photos"][0]
    assert (photo["width"], photo["height"]) == (1000, 2000)

    [path] = media.iterdir()
    assert path.suffix == ".jpg"  # from the content, not from the uploaded name
    assert len(path.stem) == 32
    with Image.open(path) as stored:
        assert stored.size == (1000, 2000)
        assert not stored.getexif()
    assert b"SecretCamera" not in path.read_bytes()
    served = api.get(photo["url"])
    assert served.headers["content-type"] == "image/jpeg"
    assert served.content == path.read_bytes()


@pytest.mark.parametrize("fmt", ["PNG", "WEBP"])
def test_other_formats_are_kept(api: TestClient, db: Session, fmt: str) -> None:
    record = create(api, db, "a@example.com")
    photo = upload(api, record["id"], image_bytes(fmt)).json()["photos"][0]
    assert api.get(photo["url"]).headers["content-type"] == f"image/{fmt.lower()}"


def test_size_limit(api: TestClient, db: Session, media: Path) -> None:
    record = create(api, db, "a@example.com")
    data = image_bytes() + b"\0" * photos.MAX_BYTES
    response = upload(api, record["id"], data)
    assert response.status_code == 413
    assert response.json()["code"] == "file_too_large"
    assert list(media.iterdir()) == []


def test_pixel_limit(api: TestClient, db: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(photos, "MAX_PIXELS", 1000)
    record = create(api, db, "a@example.com")
    assert upload(api, record["id"], image_bytes()).json()["code"] == "image_too_large"


def test_three_photos_at_most_and_files_are_removed(
    api: TestClient, db: Session, media: Path
) -> None:
    record = create(api, db, "a@example.com")
    for _ in range(3):
        response = upload(api, record["id"], image_bytes())
        assert response.status_code == 201
    fourth = upload(api, record["id"], image_bytes())
    assert (fourth.status_code, fourth.json()["code"]) == (409, "too_many_photos")
    assert len(list(media.iterdir())) == 3

    first = response.json()["photos"][0]
    assert api.delete(f"{URL}/{record['id']}/photos/{first['id']}").status_code == 204
    assert len(list(media.iterdir())) == 2
    assert api.delete(f"{URL}/{record['id']}").status_code == 204
    assert list(media.iterdir()) == []
