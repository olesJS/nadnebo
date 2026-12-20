"""Monthly club report as XLSX (SPEC §3 М10)."""

import re
from datetime import UTC, datetime
from io import BytesIO

from openpyxl import Workbook
from openpyxl.styles import Font
from openpyxl.utils import get_column_letter
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import Range
from sqlalchemy.orm import Session

from app.core.errors import ApiError
from app.core.localtime import LOCAL_TZ
from app.models import Club, ClubGear, Event, EventRegistration, GearBooking, User
from app.models.enums import BookingStatus, EventStatus, RegistrationStatus

MEDIA_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"

EVENT_HEADERS = [
    "Подія",
    "Початок (Київ)",
    "Місце",
    "Статус",
    "Місткість",
    "Записано",
    "Прийшло",
    "Не прийшло",
    "Заповненість, %",
]
BOOKING_HEADERS = ["Обладнання", "Хто бронював", "Початок (Київ)", "Кінець (Київ)", "Статус"]
STATUS_UK = {
    EventStatus.planned: "Заплановано",
    EventStatus.cancelled: "Скасовано",
    EventStatus.finished: "Завершено",
    BookingStatus.requested: "Запит",
    BookingStatus.confirmed: "Підтверджено",
    BookingStatus.returned: "Повернуто",
    BookingStatus.cancelled: "Скасовано",
}
# People who hold a seat: still registered, or marked after the event.
SEATED = (RegistrationStatus.registered, RegistrationStatus.attended, RegistrationStatus.no_show)
# Report months the UI offers too (`min`/`max` of the month field)
MIN_YEAR, MAX_YEAR = 2000, 2100


def parse_month(value: str) -> tuple[datetime, datetime]:
    """Month "YYYY-MM" -> [start, end) of that calendar month in Kyiv, as UTC instants."""
    if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", value):
        raise ApiError(422, "invalid_month", "Місяць має бути у форматі РРРР-ММ")
    year, month = int(value[:4]), int(value[5:])
    if not MIN_YEAR <= year <= MAX_YEAR:
        message = f"Рік звіту має бути від {MIN_YEAR} до {MAX_YEAR}"
        raise ApiError(422, "month_out_of_range", message)
    start = datetime(year, month, 1, tzinfo=LOCAL_TZ)
    end = datetime(year + month // 12, month % 12 + 1, 1, tzinfo=LOCAL_TZ)
    return start.astimezone(UTC), end.astimezone(UTC)


def _local(moment: datetime) -> str:
    return f"{moment.astimezone(LOCAL_TZ):%d.%m.%Y %H:%M}"


def _sheet(ws, headers: list[str], rows: list[list]) -> None:
    ws.append(headers)
    for cell in ws[1]:
        cell.font = Font(bold=True)
    for row in rows:
        ws.append(row)
    ws.freeze_panes = "A2"
    for index, header in enumerate(headers, start=1):
        width = max([len(header), *(len(str(r[index - 1])) for r in rows)])
        ws.column_dimensions[get_column_letter(index)].width = min(max(width + 2, 12), 48)


def club_report(db: Session, club_id: int, month: str) -> tuple[bytes, str]:
    """The workbook bytes and a file name for the club's events and gear bookings in `month`."""
    start, end = parse_month(month)
    club = db.get(Club, club_id)
    if club is None:
        raise ApiError(404, "not_found", "Клуб не знайдено")

    event_rows: list[list] = []
    for event in db.scalars(
        select(Event)
        .where(Event.club_id == club_id, Event.starts_at >= start, Event.starts_at < end)
        .order_by(Event.starts_at)
    ):
        counts = dict.fromkeys(RegistrationStatus, 0)
        for (status,) in db.execute(
            select(EventRegistration.status).where(EventRegistration.event_id == event.id)
        ):
            counts[status] += 1
        seated = sum(counts[s] for s in SEATED)
        event_rows.append(
            [
                event.title,
                _local(event.starts_at),
                event.place_name,
                STATUS_UK[event.status],
                event.capacity,
                seated,
                counts[RegistrationStatus.attended],
                counts[RegistrationStatus.no_show],
                round(seated / event.capacity * 100, 1),  # fill rate = seated / capacity
            ]
        )

    window = Range(start, end, bounds="[)")  # F14: overlap with the month
    booking_rows: list[list] = []
    bookings = db.execute(
        select(GearBooking, ClubGear.name, User.display_name)
        .join(ClubGear, ClubGear.id == GearBooking.gear_id)
        .join(User, User.id == GearBooking.user_id)
        .where(ClubGear.club_id == club_id, GearBooking.period.op("&&")(window))
        .order_by(GearBooking.period)
    )
    for booking, gear_name, user_name in bookings:
        booking_rows.append(
            [
                gear_name,
                user_name,
                _local(booking.period.lower),
                _local(booking.period.upper),
                STATUS_UK[booking.status],
            ]
        )

    wb = Workbook()
    summary = wb.active
    summary.title = "Підсумок"
    capacity, seated = sum(r[4] for r in event_rows), sum(r[5] for r in event_rows)
    _sheet(
        summary,
        ["Показник", "Значення"],
        [
            ["Клуб", club.name],
            ["Місяць", month],
            ["Подій", len(event_rows)],
            ["Записано", seated],
            ["Прийшло", sum(r[6] for r in event_rows)],
            ["Не прийшло", sum(r[7] for r in event_rows)],
            ["Заповненість, %", round(seated / capacity * 100, 1) if capacity else 0],
            ["Бронювань обладнання", len(booking_rows)],
        ],
    )
    _sheet(wb.create_sheet("Події"), EVENT_HEADERS, event_rows)
    _sheet(wb.create_sheet("Бронювання"), BOOKING_HEADERS, booking_rows)

    buffer = BytesIO()
    wb.save(buffer)
    return buffer.getvalue(), f"club-{club_id}-{month}.xlsx"
