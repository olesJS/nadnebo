from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from tests.api.test_auth import PASSWORD, login, make_user

URL = "/api/v1/me/locations"
HOME = {"name": "Дім", "lat": 49.84, "lon": 24.03, "elevation_m": 296, "bortle": 7}
FIELD = {"name": "Поле", "lat": 49.95, "lon": 23.8, "bortle": 3}


def sign_in(api: TestClient, db: Session, email: str = "loc@example.com") -> None:
    make_user(db, email)
    assert login(api, email, PASSWORD).status_code == 200


def defaults(api: TestClient) -> dict[str, bool]:
    return {x["name"]: x["is_default"] for x in api.get(URL).json()}


def test_guest_cannot_use_locations(api: TestClient) -> None:
    assert api.get(URL).status_code == 401
    assert api.post(URL, json=HOME).status_code == 401


def test_create_update_delete_keeps_one_default(api: TestClient, db: Session) -> None:
    sign_in(api, db)
    home = api.post(URL, json=HOME)
    assert home.status_code == 201
    assert home.json() == {**HOME, "id": home.json()["id"], "is_default": True}
    field = api.post(URL, json=FIELD).json()
    assert field["elevation_m"] == 0
    assert defaults(api) == {"Дім": True, "Поле": False}

    changed = api.put(f"{URL}/{field['id']}", json={**FIELD, "bortle": 2, "is_default": True})
    assert changed.json()["bortle"] == 2
    assert defaults(api) == {"Дім": False, "Поле": True}
    # Editing the default without the flag does not leave the user without one.
    api.put(f"{URL}/{field['id']}", json=FIELD)
    assert defaults(api) == {"Дім": False, "Поле": True}

    assert api.delete(f"{URL}/{field['id']}").status_code == 204
    assert defaults(api) == {"Дім": True}


def test_invalid_values_are_rejected(api: TestClient, db: Session) -> None:
    sign_in(api, db)
    for bad in ({"lat": 91}, {"lon": -181}, {"bortle": 0}, {"bortle": 10}, {"name": "  "}):
        assert api.post(URL, json={**HOME, **bad}).status_code == 422, bad


def test_other_users_location_is_not_found(api: TestClient, db: Session) -> None:
    sign_in(api, db, "owner@example.com")
    location_id = api.post(URL, json=HOME).json()["id"]
    sign_in(api, db, "other@example.com")
    assert api.get(URL).json() == []
    assert api.put(f"{URL}/{location_id}", json=FIELD).status_code == 404
    assert api.delete(f"{URL}/{location_id}").status_code == 404
    response = api.get("/api/v1/passes", params={"location_id": location_id})
    assert response.status_code == 404
