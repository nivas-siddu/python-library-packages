"""Tests for parse_datetime and format_duration (src/pyutils_kit/_dates.py).

These tests are the contract from DESIGN.md. Error rule (DESIGN.md, decision 2):
bad *data* raises ConversionError; API *misuse* raises a built-in error.

parse_datetime never returns a naive datetime (one without a timezone): this
is the package's datetime policy, which to_jsonable will reuse.
"""

import math
from datetime import UTC, date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import pytest

from pyutils_kit import ConversionError, format_duration, parse_datetime

IST = timezone(timedelta(hours=5, minutes=30))
EST = timezone(timedelta(hours=-5))


def _zone(name: str) -> ZoneInfo:
    """Return a ZoneInfo, or skip if the system has no time zone database."""
    try:
        return ZoneInfo(name)
    except ZoneInfoNotFoundError:
        pytest.skip(f"no time zone data for {name}")


# --- parse_datetime: aware input ------------------------------------------------------


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        pytest.param(
            "2026-12-04T10:15:00Z",
            datetime(2026, 12, 4, 10, 15, tzinfo=UTC),
            id="trailing-z",
        ),
        pytest.param(
            "2026-12-04T10:15:00+00:00",
            datetime(2026, 12, 4, 10, 15, tzinfo=UTC),
            id="zero-offset",
        ),
        pytest.param(
            "2026-12-04T10:15:00+05:30",
            datetime(2026, 12, 4, 10, 15, tzinfo=IST),
            id="positive-offset",
        ),
        pytest.param(
            "2026-12-04T10:15:00-05:00",
            datetime(2026, 12, 4, 10, 15, tzinfo=EST),
            id="negative-offset",
        ),
        pytest.param(
            "2026-12-04 10:15:00+05:30",
            datetime(2026, 12, 4, 10, 15, tzinfo=IST),
            id="space-separator",
        ),
        pytest.param(
            "2026-12-04T10:15Z",
            datetime(2026, 12, 4, 10, 15, tzinfo=UTC),
            id="no-seconds",
        ),
        pytest.param(
            "2026-12-04T10:15:00.123Z",
            datetime(2026, 12, 4, 10, 15, 0, 123_000, tzinfo=UTC),
            id="milliseconds",
        ),
        pytest.param(
            "2026-12-04T10:15:00.123456Z",
            datetime(2026, 12, 4, 10, 15, 0, 123_456, tzinfo=UTC),
            id="microseconds",
        ),
        pytest.param(
            "20261204T101500Z",
            datetime(2026, 12, 4, 10, 15, tzinfo=UTC),
            id="basic-format",
        ),
        pytest.param(
            "  2026-12-04T10:15:00Z\n",
            datetime(2026, 12, 4, 10, 15, tzinfo=UTC),
            id="surrounding-whitespace",
        ),
    ],
)
def test_parse_datetime_aware(value: str, expected: datetime) -> None:
    result = parse_datetime(value)
    assert result == expected
    assert result.utcoffset() == expected.utcoffset()


def test_parse_datetime_keeps_the_offset_instead_of_converting_to_utc() -> None:
    # 10:15 at +05:30 stays 10:15 at +05:30; it is not turned into 04:45 UTC.
    result = parse_datetime("2026-12-04T10:15:00+05:30")
    assert (result.hour, result.minute) == (10, 15)
    assert result.utcoffset() == timedelta(hours=5, minutes=30)


@pytest.mark.parametrize(
    "value",
    [
        "2026-12-04T10:15:00Z",
        "2026-12-04T10:15:00+05:30",
        "2026-12-04T10:15:00-05:00",
        "2026-12-04T10:15:00.123456+00:00",
    ],
)
def test_parse_datetime_round_trips_isoformat(value: str) -> None:
    result = parse_datetime(value)
    assert parse_datetime(result.isoformat()) == result


# --- parse_datetime: naive input ------------------------------------------------------


def test_parse_datetime_rejects_naive_input_without_assume_tz() -> None:
    with pytest.raises(ConversionError, match="assume_tz"):
        parse_datetime("2026-12-04T10:15:00")


@pytest.mark.parametrize(
    ("assume_tz", "expected_offset"),
    [
        pytest.param(UTC, timedelta(0), id="utc"),
        pytest.param(IST, timedelta(hours=5, minutes=30), id="fixed-offset"),
    ],
)
def test_parse_datetime_assume_tz_attaches_to_naive_input(
    assume_tz: timezone, expected_offset: timedelta
) -> None:
    # assume_tz says what zone the wall-clock time is in: the clock time is
    # kept and the zone attached (replace), not converted (astimezone).
    result = parse_datetime("2026-12-04T10:15:00", assume_tz=assume_tz)
    assert (result.hour, result.minute) == (10, 15)
    assert result.utcoffset() == expected_offset


@pytest.mark.parametrize(
    ("value", "expected_offset"),
    [
        pytest.param("2026-01-15T12:00:00", timedelta(hours=1), id="winter-cet"),
        pytest.param("2026-07-15T12:00:00", timedelta(hours=2), id="summer-cest"),
    ],
)
def test_parse_datetime_assume_tz_follows_daylight_saving(
    value: str, expected_offset: timedelta
) -> None:
    result = parse_datetime(value, assume_tz=_zone("Europe/Berlin"))
    assert result.hour == 12
    assert result.utcoffset() == expected_offset


def test_parse_datetime_assume_tz_is_ignored_for_aware_input() -> None:
    # The input's own offset wins: assume_tz only fills in a missing zone.
    result = parse_datetime("2026-12-04T10:15:00+05:30", assume_tz=EST)
    assert result.utcoffset() == timedelta(hours=5, minutes=30)
    assert result.hour == 10


@pytest.mark.parametrize(
    "value",
    [
        "2026-12-04T10:15:00Z",
        "2026-12-04T10:15:00",
        "2026-12-04 10:15",
    ],
)
def test_parse_datetime_never_returns_naive(value: str) -> None:
    result = parse_datetime(value, assume_tz=UTC)
    assert result.tzinfo is not None
    assert result.utcoffset() is not None


# --- parse_datetime: rejected data ----------------------------------------------------


@pytest.mark.parametrize(
    "value",
    [
        pytest.param("", id="empty"),
        pytest.param("   ", id="whitespace-only"),
        pytest.param("not a date", id="text"),
        pytest.param("12/04/2026 10:15", id="us-format"),
        pytest.param("04.12.2026 10:15", id="european-format"),
        pytest.param("1733307300", id="epoch-seconds"),
        pytest.param("2026-13-01T00:00:00Z", id="month-13"),
        pytest.param("2026-02-30T00:00:00Z", id="february-30"),
        pytest.param("2026-12-04T25:00:00Z", id="hour-25"),
        # datetime cannot represent a leap second.
        pytest.param("2026-12-31T23:59:60Z", id="leap-second"),
        pytest.param("Fri, 04 Dec 2026 10:15:00 GMT", id="rfc-2822"),
    ],
)
def test_parse_datetime_rejects_bad_data(value: str) -> None:
    with pytest.raises(ConversionError):
        parse_datetime(value, assume_tz=UTC)


@pytest.mark.parametrize(
    "value",
    [
        pytest.param("2026-12-04", id="extended"),
        pytest.param("20261204", id="basic"),
        pytest.param("2026-W49-5", id="week-date"),
    ],
)
def test_parse_datetime_rejects_date_only_input(value: str) -> None:
    # A date is not a point in time. datetime.fromisoformat would silently
    # make it midnight; parse_datetime refuses, even with assume_tz.
    with pytest.raises(ConversionError, match="date"):
        parse_datetime(value, assume_tz=UTC)


def test_parse_datetime_error_message_shows_the_value() -> None:
    with pytest.raises(ConversionError, match="not a date"):
        parse_datetime("not a date")


def test_parse_datetime_chains_the_original_exception() -> None:
    with pytest.raises(ConversionError) as excinfo:
        parse_datetime("2026-02-30T00:00:00Z")
    assert isinstance(excinfo.value.__cause__, ValueError)


# --- parse_datetime: API misuse -------------------------------------------------------


@pytest.mark.parametrize(
    "value",
    [
        pytest.param(None, id="none"),
        pytest.param(b"2026-12-04T10:15:00Z", id="bytes"),
        pytest.param(1_733_307_300, id="int"),
        pytest.param(datetime(2026, 12, 4, tzinfo=UTC), id="datetime"),
        pytest.param(date(2026, 12, 4), id="date"),
    ],
)
def test_parse_datetime_rejects_non_str(value: object) -> None:
    with pytest.raises(TypeError):
        parse_datetime(value)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "assume_tz",
    [
        pytest.param("UTC", id="str"),
        pytest.param(timedelta(hours=1), id="timedelta"),
        pytest.param(0, id="int"),
    ],
)
def test_parse_datetime_rejects_assume_tz_that_is_not_a_tzinfo(
    assume_tz: object,
) -> None:
    with pytest.raises(TypeError, match="assume_tz"):
        parse_datetime("2026-12-04T10:15:00", assume_tz=assume_tz)  # type: ignore[arg-type]


# --- format_duration ------------------------------------------------------------------
# Format: under 1 s, whole milliseconds ("450ms"); from 1 s to under 1 min,
# seconds with one decimal ("1.5s"); from 1 min, whole d/h/m/s units with
# zero units left out ("1h 5s"). The value is rounded once, *before* the
# format is chosen, so rounding up crosses into the next format ("1m").


@pytest.mark.parametrize(
    ("seconds", "expected"),
    [
        pytest.param(0, "0s", id="zero"),
        pytest.param(0.0, "0s", id="zero-float"),
        pytest.param(-0.0, "0s", id="negative-zero"),
        pytest.param(0.0004, "0ms", id="below-half-a-millisecond"),
        pytest.param(0.001, "1ms", id="one-millisecond"),
        pytest.param(0.45, "450ms", id="design-example-ms"),
        pytest.param(0.9994, "999ms", id="just-below-one-second"),
    ],
)
def test_format_duration_milliseconds(seconds: float, expected: str) -> None:
    assert format_duration(seconds) == expected


@pytest.mark.parametrize(
    ("seconds", "expected"),
    [
        pytest.param(1, "1.0s", id="one"),
        pytest.param(1.5, "1.5s", id="fraction"),
        pytest.param(12.34, "12.3s", id="rounded-to-tenths"),
        pytest.param(59.94, "59.9s", id="just-below-a-minute"),
    ],
)
def test_format_duration_seconds(seconds: float, expected: str) -> None:
    assert format_duration(seconds) == expected


@pytest.mark.parametrize(
    ("seconds", "expected"),
    [
        pytest.param(60, "1m", id="one-minute"),
        pytest.param(61, "1m 1s", id="minute-and-second"),
        pytest.param(90, "1m 30s", id="ninety-seconds"),
        pytest.param(60.4, "1m", id="rounds-down-to-whole-seconds"),
        pytest.param(60.6, "1m 1s", id="rounds-up-to-whole-seconds"),
        pytest.param(3600, "1h", id="one-hour"),
        pytest.param(3601, "1h 1s", id="zero-minutes-left-out"),
        pytest.param(3725, "1h 2m 5s", id="design-example"),
        pytest.param(3725.0, "1h 2m 5s", id="design-example-float"),
        pytest.param(86_400, "1d", id="one-day"),
        pytest.param(90_061, "1d 1h 1m 1s", id="every-unit"),
        pytest.param(864_000, "10d", id="days-are-the-largest-unit"),
    ],
)
def test_format_duration_units(seconds: float, expected: str) -> None:
    assert format_duration(seconds) == expected


@pytest.mark.parametrize(
    ("seconds", "expected"),
    [
        # 999.6 ms rounds to 1000 ms, which is shown as seconds.
        pytest.param(0.9996, "1.0s", id="ms-to-seconds"),
        # DESIGN.md: 59.9996 must never print "60s" (or "60.0s").
        pytest.param(59.9996, "1m", id="design-example"),
        pytest.param(59.96, "1m", id="seconds-to-minutes"),
        pytest.param(3599.6, "1h", id="minutes-to-hours"),
        pytest.param(86_399.6, "1d", id="hours-to-days"),
    ],
)
def test_format_duration_rounding_carries_into_the_next_format(
    seconds: float, expected: str
) -> None:
    assert format_duration(seconds) == expected


@pytest.mark.parametrize(
    "seconds",
    [0.0004, 0.45, 0.9996, 1.5, 59.94, 59.9996, 61, 3599.6, 3725, 86_399.6, 90_061],
)
def test_format_duration_never_shows_an_overflowing_unit(seconds: float) -> None:
    text = format_duration(seconds)
    assert "1000ms" not in text
    assert "60.0s" not in text
    for part in text.split():
        if part.endswith(("s", "m", "h")) and not part.endswith("ms"):
            value = float(part[:-1])
            limit = 24 if part.endswith("h") else 60
            assert value < limit, text


# --- format_duration: API misuse ------------------------------------------------------


@pytest.mark.parametrize(
    "seconds",
    [
        pytest.param(-1, id="negative"),
        pytest.param(-0.001, id="slightly-negative"),
        pytest.param(math.nan, id="nan"),
        pytest.param(math.inf, id="inf"),
    ],
)
def test_format_duration_rejects_values_it_cannot_show(seconds: float) -> None:
    with pytest.raises(ValueError, match="seconds") as excinfo:
        format_duration(seconds)
    assert not isinstance(excinfo.value, ConversionError)


@pytest.mark.parametrize(
    "seconds",
    [
        pytest.param(True, id="bool"),  # bool is an int subclass: reject it
        pytest.param("60", id="str"),
        pytest.param(None, id="none"),
        # Pass timedelta.total_seconds() instead.
        pytest.param(timedelta(seconds=60), id="timedelta"),
    ],
)
def test_format_duration_rejects_wrong_types(seconds: object) -> None:
    with pytest.raises(TypeError):
        format_duration(seconds)  # type: ignore[arg-type]
