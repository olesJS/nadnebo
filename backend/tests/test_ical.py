from datetime import UTC, datetime

from app.services import ical


def test_escape_text() -> None:
    assert ical.escape_text("a\\b;c,d\ne") == "a\\\\b\\;c\\,d\\ne"


def test_fold_line_limits_octets_and_keeps_text() -> None:
    line = "DESCRIPTION:" + "Проліт, " * 30
    folded = ical.fold_line(line)
    chunks = folded.split("\r\n")
    assert all(len(c.encode()) <= 75 for c in chunks)
    assert all(c.startswith(" ") for c in chunks[1:])
    assert "".join([chunks[0], *[c[1:] for c in chunks[1:]]]) == line  # no split inside a char


def test_build_event_shape() -> None:
    text = ical.build_event(
        uid="x@nadnebo",
        start=datetime(2026, 12, 20, 16, 5, tzinfo=UTC),
        end=datetime(2026, 12, 20, 16, 11, tzinfo=UTC),
        summary="A, B",
        description="line1\nline2",
        location="Lviv",
        now=datetime(2026, 12, 19, tzinfo=UTC),
    )
    assert text.endswith("END:VCALENDAR\r\n") and "\n" not in text.replace("\r\n", "")
    assert "DTSTART:20261220T160500Z\r\n" in text and "DTEND:20261220T161100Z\r\n" in text
    assert "DTSTAMP:20261219T000000Z\r\n" in text and "SUMMARY:A\\, B\r\n" in text
    assert "DESCRIPTION:line1\\nline2\r\n" in text
