from datetime import UTC, datetime
from io import BytesIO

from fastapi.testclient import TestClient
from openpyxl import load_workbook
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import Range
from sqlalchemy.orm import Session

from app.models import ClubGear, Event, EventRegistration, GearBooking, User
from app.models.enums import BookingStatus, RegistrationStatus
from app.services.reports import EVENT_HEADERS, MEDIA_TYPE, parse_month
from tests.api.test_clubs import sign_in
from tests.api.test_events import setup_event

API = "/api/v1"


def url(club_id: int, month: str) -> str:
    return f"{API}/reports/club/{club_id}.xlsx?month={month}"


def test_month_bounds_follow_kyiv_time() -> None:
    # Winter (UTC+2) and summer (UTC+3): the month starts at local midnight.
    assert parse_month("2027-01") == (
        datetime(2026, 12, 31, 22, tzinfo=UTC),
        datetime(2027, 1, 31, 22, tzinfo=UTC),
    )
    assert parse_month("2027-07")[0] == datetime(2027, 6, 30, 21, tzinfo=UTC)
    assert parse_month("2027-12")[1] == datetime(2027, 12, 31, 22, tzinfo=UTC)


def test_report_has_headers_and_sums(api: TestClient, db: Session) -> None:
    club_id, event_id = setup_event(api, db, 4, "a@example.com", "b@example.com", "c@example.com")
    event = db.get(Event, event_id)
    # Keep the event safely inside its month in Kyiv time.
    event.starts_at = event.starts_at.replace(day=15, hour=12)
    event.ends_at = event.starts_at.replace(hour=15)
    month = f"{event.starts_at:%Y-%m}"
    for email, status in [
        ("a@example.com", RegistrationStatus.attended),
        ("b@example.com", RegistrationStatus.attended),
        ("c@example.com", RegistrationStatus.no_show),
    ]:
        user = db.scalar(select(User).where(User.email == email))
        db.add(EventRegistration(event_id=event_id, user_id=user.id, status=status))
    gear = ClubGear(club_id=club_id, name="Добсон 200 мм")
    db.add(gear)
    db.flush()
    start = event.starts_at.replace(hour=18)
    db.add(
        GearBooking(
            gear_id=gear.id,
            user_id=db.scalar(select(User.id).where(User.email == "a@example.com")),
            period=Range(start, start.replace(hour=20), bounds="[)"),
            status=BookingStatus.confirmed,
        )
    )
    db.commit()

    sign_in(api, db, "org@example.com")
    response = api.get(url(club_id, month))
    assert response.status_code == 200
    assert response.headers["content-type"] == MEDIA_TYPE
    assert "attachment" in response.headers["content-disposition"]

    wb = load_workbook(BytesIO(response.content))
    assert wb.sheetnames == ["Підсумок", "Події", "Бронювання"]
    events_sheet = list(wb["Події"].values)
    assert list(events_sheet[0]) == EVENT_HEADERS
    row = events_sheet[1]
    assert row[0] == "Спостереження МКС"
    # capacity 4, seated 3, attended 2, no-show 1, fill 75 %
    assert row[4:] == (4, 3, 2, 1, 75.0)
    summary = dict(list(wb["Підсумок"].values)[1:])
    assert summary["Подій"] == 1
    assert (summary["Записано"], summary["Прийшло"], summary["Не прийшло"]) == (3, 2, 1)
    assert summary["Заповненість, %"] == 75.0
    assert summary["Бронювань обладнання"] == 1
    bookings = list(wb["Бронювання"].values)
    assert bookings[0][0] == "Обладнання" and bookings[1][0] == "Добсон 200 мм"


def test_other_month_is_empty_and_rules(api: TestClient, db: Session) -> None:
    club_id, _ = setup_event(api, db, 2, "a@example.com")
    sign_in(api, db, "org@example.com")
    wb = load_workbook(BytesIO(api.get(url(club_id, "2020-01")).content))
    assert len(list(wb["Події"].values)) == 1  # headers only
    assert dict(list(wb["Підсумок"].values)[1:])["Заповненість, %"] == 0

    assert api.get(url(club_id, "2027-13")).status_code == 422
    assert api.get(url(club_id, "bad")).status_code == 422
    # Years outside 2000–2100 (year 0 and 9999 used to crash the date arithmetic with 500)
    for month in ("0000-01", "1999-12", "2101-01", "9999-12"):
        res = api.get(url(club_id, month))
        assert res.status_code == 422, month
        assert res.json()["code"] == "month_out_of_range"
        assert "2000" in res.json()["detail"]
    assert api.get(url(club_id, "2000-01")).status_code == 200
    assert api.get(url(club_id, "2100-12")).status_code == 200

    sign_in(api, db, "a@example.com")  # an approved member, not an organizer
    assert api.get(url(club_id, "2027-01")).status_code == 403
    api.cookies.clear()
    assert api.get(url(club_id, "2027-01")).status_code == 401
