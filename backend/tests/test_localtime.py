from datetime import UTC, datetime

from app.core.localtime import format_local


def test_format_local_follows_kyiv_winter_and_summer_time() -> None:
    assert format_local(datetime(2027, 1, 16, 16, 0, tzinfo=UTC)) == "16.01.2027 18:00 EET"
    assert format_local(datetime(2027, 7, 16, 16, 0, tzinfo=UTC)) == "16.07.2027 19:00 EEST"
    # Late UTC evening is already the next day in Kyiv.
    assert format_local(datetime(2027, 1, 16, 23, 30, tzinfo=UTC)) == "17.01.2027 01:30 EET"
