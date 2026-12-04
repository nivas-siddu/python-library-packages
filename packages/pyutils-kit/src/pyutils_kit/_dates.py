"""Parse timestamps into timezone-aware datetimes, and format durations.

The package's datetime policy: a datetime without a timezone (a "naive" one)
is ambiguous, so parse_datetime never returns one.
"""

import math
from datetime import date, datetime, tzinfo

from pyutils_kit.exceptions import ConversionError

_SECONDS_PER_UNIT = (("d", 86_400), ("h", 3_600), ("m", 60), ("s", 1))


def parse_datetime(value: str, *, assume_tz: tzinfo | None = None) -> datetime:
    """Parse an ISO 8601 timestamp into a timezone-aware datetime.

    Accepts what ``datetime.fromisoformat`` accepts on Python 3.11, such as
    ``"2026-12-04T10:15:00Z"``, ``"2026-12-04 10:15:00+05:30"`` and
    ``"20261204T101500Z"``, ignoring surrounding whitespace. The input's
    offset is kept, not converted to UTC.

    Input without a timezone is ambiguous. It raises unless ``assume_tz``
    says which zone its wall-clock time is in; the zone is then attached to
    that time, not converted into it. A date with no time, such as
    ``"2026-12-04"``, is not a point in time and is always rejected.

    Args:
        value: The timestamp to parse.
        assume_tz: The zone of a timestamp that has none. Ignored when
            ``value`` has its own offset.

    Returns:
        A timezone-aware datetime.

    Raises:
        ConversionError: ``value`` is not an ISO 8601 date and time, is a
            date with no time, or has no timezone and ``assume_tz`` is not
            given.
        TypeError: ``value`` is not a ``str``, or ``assume_tz`` is not a
            ``tzinfo``.

    Examples:
        >>> parse_datetime("2026-12-04T10:15:00Z")
        datetime.datetime(2026, 12, 4, 10, 15, tzinfo=datetime.timezone.utc)
        >>> from datetime import UTC
        >>> parse_datetime("2026-12-04 10:15", assume_tz=UTC).isoformat()
        '2026-12-04T10:15:00+00:00'
    """
    if not isinstance(value, str):
        raise TypeError(f"value must be a str, not {type(value).__name__}")
    if assume_tz is not None and not isinstance(assume_tz, tzinfo):
        raise TypeError(
            f"assume_tz must be a tzinfo, such as datetime.UTC or a "
            f"zoneinfo.ZoneInfo, not {type(assume_tz).__name__}"
        )

    text = value.strip()
    # fromisoformat accepts a bare date and returns midnight; refuse instead.
    if _is_date_only(text):
        raise ConversionError(
            f"cannot parse {value!r} as a datetime: it is a date with no time"
        )
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError as exc:
        raise ConversionError(
            f"cannot parse {value!r} as an ISO 8601 datetime"
        ) from exc

    if parsed.tzinfo is None:
        if assume_tz is None:
            raise ConversionError(
                f"{value!r} has no timezone; pass assume_tz to say which "
                "zone its time is in"
            )
        # replace, not astimezone: the clock time stays as written.
        parsed = parsed.replace(tzinfo=assume_tz)
    return parsed


def format_duration(seconds: float) -> str:
    """Format a duration in seconds as a short human-readable string.

    Under 1 second: whole milliseconds (``"450ms"``). From 1 second to under
    1 minute: seconds with one decimal (``"1.5s"``). From 1 minute: whole
    days, hours, minutes and seconds, leaving out zero units
    (``"1h 2m 5s"``, ``"1h 5s"``). Zero is ``"0s"``.

    The value is rounded before the format is chosen, so rounding up moves
    to the next format: ``59.9996`` gives ``"1m"``, never ``"60.0s"``.

    Args:
        seconds: The duration. For a ``timedelta``, pass
            ``td.total_seconds()``.

    Returns:
        The formatted duration.

    Raises:
        TypeError: ``seconds`` is not an ``int`` or ``float``, or is a
            ``bool``.
        ValueError: ``seconds`` is negative, NaN or infinite.

    Examples:
        >>> format_duration(3725)
        '1h 2m 5s'
        >>> format_duration(0.45)
        '450ms'
    """
    # bool first: it is a subclass of int.
    if isinstance(seconds, bool) or not isinstance(seconds, int | float):
        raise TypeError(
            f"seconds must be an int or float, not {type(seconds).__name__}; "
            "for a timedelta, pass td.total_seconds()"
        )
    if not math.isfinite(seconds) or seconds < 0:
        raise ValueError(
            f"seconds must be a finite, non-negative number, got {seconds!r}"
        )
    if seconds == 0:
        return "0s"

    # Each branch rounds, then falls through if rounding reached the next
    # format. The comparisons first keep huge values away from `* 1000`.
    if seconds < 1:
        milliseconds = round(seconds * 1000)
        if milliseconds < 1000:
            return f"{milliseconds}ms"
    if seconds < 60:
        tenths = round(seconds * 10)
        if tenths < 600:
            return f"{tenths // 10}.{tenths % 10}s"

    remaining = round(seconds)
    parts: list[str] = []
    for unit, size in _SECONDS_PER_UNIT:
        count, remaining = divmod(remaining, size)
        if count:
            parts.append(f"{count}{unit}")
    return " ".join(parts)


def _is_date_only(text: str) -> bool:
    """Return True if ``text`` is an ISO 8601 date with no time part."""
    try:
        date.fromisoformat(text)
    except ValueError:
        return False
    return True
