"""Minimal RFC 5545 writer for single-event calendar files (SPEC §3 М2, М11)."""

from datetime import UTC, datetime

PRODID = "-//NadNebo//UA"
FOLD_OCTETS = 75


def escape_text(value: str) -> str:
    """Escape TEXT values: backslash, semicolon, comma and newlines (RFC 5545 §3.3.11)."""
    return (
        value.replace("\\", "\\\\")
        .replace(";", "\\;")
        .replace(",", "\\,")
        .replace("\r\n", "\\n")
        .replace("\n", "\\n")
        .replace("\r", "\\n")
    )


def fold_line(line: str) -> str:
    """Fold to at most 75 octets per line; continuation lines start with one space."""
    parts: list[str] = []
    current = b""
    limit = FOLD_OCTETS
    for ch in line:
        encoded = ch.encode("utf-8")
        if len(current) + len(encoded) > limit:
            parts.append(current.decode("utf-8"))
            current = b""
            limit = FOLD_OCTETS - 1  # the leading space counts
        current += encoded
    parts.append(current.decode("utf-8"))
    return "\r\n ".join(parts)


def format_utc(moment: datetime) -> str:
    return moment.astimezone(UTC).strftime("%Y%m%dT%H%M%SZ")


def build_event(
    *,
    uid: str,
    start: datetime,
    end: datetime,
    summary: str,
    description: str | None,
    location: str,
    now: datetime | None = None,
) -> str:
    """A VCALENDAR with one VEVENT, CRLF-terminated, times in UTC with `Z`."""
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        f"PRODID:{PRODID}",
        "CALSCALE:GREGORIAN",
        "BEGIN:VEVENT",
        f"UID:{uid}",
        f"DTSTAMP:{format_utc(now or datetime.now(UTC))}",
        f"DTSTART:{format_utc(start)}",
        f"DTEND:{format_utc(end)}",
        f"SUMMARY:{escape_text(summary)}",
    ]
    if description:
        lines.append(f"DESCRIPTION:{escape_text(description)}")
    lines.append(f"LOCATION:{escape_text(location)}")
    lines += ["END:VEVENT", "END:VCALENDAR"]
    return "".join(fold_line(line) + "\r\n" for line in lines)
