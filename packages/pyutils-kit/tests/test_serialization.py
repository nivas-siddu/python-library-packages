"""Tests for to_jsonable (src/pyutils_kit/_serialization.py).

These tests are the contract from DESIGN.md. to_jsonable takes `object`, so
every input is data: anything it cannot convert raises ConversionError, never
TypeError. Open decisions 3 and 4 are decided here: a naive datetime and a
NaN or infinite number both raise, since neither has an unambiguous JSON form.
"""

import copy
import json
import math
import re
import uuid
from collections import OrderedDict, deque
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, time, timedelta, timezone
from decimal import Decimal
from enum import Enum, IntEnum, StrEnum
from pathlib import PurePosixPath
from types import MappingProxyType
from typing import Any, assert_type

import pytest

from pyutils_kit import ConversionError, JSONValue, to_jsonable

IST = timezone(timedelta(hours=5, minutes=30))


class Color(Enum):
    RED = "red"
    GREEN = "green"
    BLUE = "blue"


class Priority(IntEnum):
    LOW = 1
    HIGH = 2


class Mode(StrEnum):
    FAST = "fast"


class Corner(Enum):
    ORIGIN = (0, 0)


class When(Enum):
    LAUNCH = datetime(2026, 12, 4, 10, 15, tzinfo=UTC)


@dataclass
class Point:
    x: int
    y: int


@dataclass
class Tagged:
    name: str
    tags: set[Color]
    created: datetime


@dataclass
class Outer:
    inner: Tagged
    points: tuple[Point, ...]


@dataclass
class Node:
    value: int
    children: list["Node"] = field(default_factory=list)


def _assert_location(message: str, location: str) -> None:
    """Assert the error message names exactly this path, not a longer one."""
    # The path must not continue: "$" must not match inside "$.a".
    assert re.search(location + r"(?![\w.\[])", message), message


# --- JSON primitives pass through -----------------------------------------------------


@pytest.mark.parametrize(
    "value",
    [None, True, False, 0, -7, 10**30, 1.5, -0.0, "", "text", "日本語"],
)
def test_to_jsonable_primitives_unchanged(value: object) -> None:
    result = to_jsonable(value)
    assert result == value
    assert type(result) is type(value)


# --- Containers -----------------------------------------------------------------------


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        pytest.param([], [], id="empty-list"),
        pytest.param({}, {}, id="empty-dict"),
        pytest.param([1, "a", None], [1, "a", None], id="list"),
        pytest.param((1, 2), [1, 2], id="tuple-to-list"),
        pytest.param(((1, 2), (3,)), [[1, 2], [3]], id="nested-tuples"),
        pytest.param(deque([1, 2]), [1, 2], id="deque"),
        pytest.param(range(3), [0, 1, 2], id="range"),
        pytest.param({"a": {"b": [1, (2, 3)]}}, {"a": {"b": [1, [2, 3]]}}, id="nested"),
        pytest.param(OrderedDict(a=1), {"a": 1}, id="ordered-dict"),
        pytest.param(MappingProxyType({"a": 1}), {"a": 1}, id="mapping-proxy"),
    ],
)
def test_to_jsonable_containers(value: object, expected: object) -> None:
    result = to_jsonable(value)
    assert result == expected
    assert type(result) is type(expected)


def test_to_jsonable_returns_new_containers() -> None:
    data = {"items": [1, 2]}
    result = to_jsonable(data)
    assert isinstance(result, dict)
    assert result is not data
    assert result["items"] is not data["items"]


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        pytest.param({3, 1, 2}, [1, 2, 3], id="set-sorted"),
        pytest.param(frozenset({"b", "a"}), ["a", "b"], id="frozenset-sorted"),
        pytest.param(set(), [], id="empty-set"),
        # Sorted *after* conversion: the Enum values, not the members.
        pytest.param({Color.RED, Color.BLUE}, ["blue", "red"], id="set-of-enums"),
        pytest.param({(2, 1), (1, 2)}, [[1, 2], [2, 1]], id="set-of-tuples"),
    ],
)
def test_to_jsonable_sets_become_sorted_lists(
    value: object, expected: list[Any]
) -> None:
    assert to_jsonable(value) == expected


def test_to_jsonable_unsortable_set_becomes_a_list_in_any_order() -> None:
    # 1 and "a" cannot be compared, so the order is not defined.
    result = to_jsonable({1, "a"})
    assert isinstance(result, list)
    assert sorted(map(str, result)) == ["1", "a"]


# --- Mapping keys ---------------------------------------------------------------------


@pytest.mark.parametrize(
    ("value", "location"),
    [
        # json.dumps would silently turn 1 into "1"; to_jsonable refuses.
        pytest.param({1: "a"}, r"\$", id="int-key"),
        pytest.param({None: "a"}, r"\$", id="none-key"),
        pytest.param({("a",): 1}, r"\$", id="tuple-key"),
        pytest.param({Color.RED: 1}, r"\$", id="enum-key"),
        pytest.param({"a": {2: "b"}}, r"\$\.a", id="nested"),
    ],
)
def test_to_jsonable_rejects_non_str_keys(value: object, location: str) -> None:
    with pytest.raises(ConversionError, match="key") as excinfo:
        to_jsonable(value)
    _assert_location(str(excinfo.value), location)


# --- Dates and times ------------------------------------------------------------------


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        pytest.param(
            datetime(2026, 12, 4, 10, 15, tzinfo=UTC),
            "2026-12-04T10:15:00+00:00",
            id="utc-datetime",
        ),
        pytest.param(
            datetime(2026, 12, 4, 10, 15, tzinfo=IST),
            "2026-12-04T10:15:00+05:30",
            id="offset-kept",
        ),
        pytest.param(
            datetime(2026, 12, 4, 10, 15, 0, 123_456, tzinfo=UTC),
            "2026-12-04T10:15:00.123456+00:00",
            id="microseconds",
        ),
        pytest.param(date(2026, 12, 4), "2026-12-04", id="date"),
        # A time of day is not a point in time, so no timezone is needed.
        pytest.param(time(10, 15), "10:15:00", id="naive-time"),
        pytest.param(time(10, 15, tzinfo=IST), "10:15:00+05:30", id="aware-time"),
    ],
)
def test_to_jsonable_dates_and_times_to_iso_8601(value: object, expected: str) -> None:
    assert to_jsonable(value) == expected


def test_to_jsonable_rejects_naive_datetime() -> None:
    # Decision 3: same policy as parse_datetime. datetime is a subclass of
    # date, so check datetime first or this would come out as a date.
    with pytest.raises(ConversionError, match="timezone"):
        to_jsonable(datetime(2026, 12, 4, 10, 15))


def test_to_jsonable_naive_datetime_error_shows_where() -> None:
    with pytest.raises(ConversionError, match=r"\$\.events\[1\]"):
        to_jsonable({"events": [datetime.now(UTC), datetime(2026, 1, 1)]})


# --- Decimal, UUID, Path --------------------------------------------------------------


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        pytest.param(Decimal("0.1"), "0.1", id="design-example"),
        # Decimal -> str, never float: float(Decimal("0.1")) is not 0.1.
        pytest.param(Decimal("1.10"), "1.10", id="trailing-zero-kept"),
        pytest.param(Decimal("-3"), "-3", id="integer"),
        pytest.param(
            Decimal("12345678901234567890.123456789"),
            "12345678901234567890.123456789",
            id="more-digits-than-a-float",
        ),
        pytest.param(
            uuid.UUID("12345678-1234-5678-1234-567812345678"),
            "12345678-1234-5678-1234-567812345678",
            id="uuid",
        ),
        pytest.param(PurePosixPath("/var/log/app.log"), "/var/log/app.log", id="path"),
    ],
)
def test_to_jsonable_to_string(value: object, expected: str) -> None:
    assert to_jsonable(value) == expected


# --- Enums ----------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        pytest.param(Color.RED, "red", id="enum"),
        pytest.param(Priority.HIGH, 2, id="int-enum"),
        pytest.param(Mode.FAST, "fast", id="str-enum"),
        # The value is converted recursively.
        pytest.param(Corner.ORIGIN, [0, 0], id="tuple-value"),
        pytest.param(When.LAUNCH, "2026-12-04T10:15:00+00:00", id="datetime-value"),
    ],
)
def test_to_jsonable_enum_to_its_value(value: Enum, expected: object) -> None:
    result = to_jsonable(value)
    assert result == expected
    # A plain JSON type, not the enum member (IntEnum and StrEnum subclass
    # int and str, so == alone would not catch that).
    assert type(result) is type(expected)


# --- Dataclasses ----------------------------------------------------------------------


def test_to_jsonable_dataclass_to_dict() -> None:
    assert to_jsonable(Point(1, 2)) == {"x": 1, "y": 2}


def test_to_jsonable_nested_dataclass_with_set_of_enums() -> None:
    # DESIGN.md: a nested dataclass holding a set holding an Enum.
    value = Outer(
        inner=Tagged(
            name="launch",
            tags={Color.RED, Color.BLUE},
            created=datetime(2026, 12, 4, 10, 15, tzinfo=UTC),
        ),
        points=(Point(0, 0), Point(1, 2)),
    )
    assert to_jsonable(value) == {
        "inner": {
            "name": "launch",
            "tags": ["blue", "red"],
            "created": "2026-12-04T10:15:00+00:00",
        },
        "points": [{"x": 0, "y": 0}, {"x": 1, "y": 2}],
    }


def test_to_jsonable_rejects_a_dataclass_class() -> None:
    # dataclasses.is_dataclass is also True for the class itself.
    with pytest.raises(ConversionError, match="type"):
        to_jsonable(Point)


# --- NaN and infinity -----------------------------------------------------------------


@pytest.mark.parametrize(
    "value",
    [
        pytest.param(math.nan, id="nan"),
        pytest.param(math.inf, id="inf"),
        pytest.param(-math.inf, id="negative-inf"),
        pytest.param(Decimal("NaN"), id="decimal-nan"),
        pytest.param(Decimal("Infinity"), id="decimal-infinity"),
    ],
)
def test_to_jsonable_rejects_nan_and_infinity(value: object) -> None:
    # Decision 4: json.dumps writes NaN and Infinity, which are not valid
    # JSON, so to_jsonable refuses rather than producing them.
    with pytest.raises(ConversionError):
        to_jsonable(value)


def test_to_jsonable_nan_error_shows_where() -> None:
    with pytest.raises(ConversionError, match=r"\$\.scores\[1\]"):
        to_jsonable({"scores": [1.0, math.nan]})


# --- Unsupported types ----------------------------------------------------------------


@pytest.mark.parametrize(
    ("value", "type_name"),
    [
        pytest.param(object(), "object", id="object"),
        # No single obvious JSON form (base64? UTF-8?), so the caller decides.
        pytest.param(b"data", "bytes", id="bytes"),
        pytest.param(bytearray(b"data"), "bytearray", id="bytearray"),
        pytest.param(complex(1, 2), "complex", id="complex"),
        # Seconds or an ISO 8601 duration? Also left to the caller.
        pytest.param(timedelta(seconds=5), "timedelta", id="timedelta"),
        pytest.param((x for x in [1]), "generator", id="generator"),
        pytest.param(len, "builtin_function_or_method", id="function"),
    ],
)
def test_to_jsonable_rejects_unsupported_types(value: object, type_name: str) -> None:
    with pytest.raises(ConversionError, match=type_name):
        to_jsonable(value)


@pytest.mark.parametrize(
    ("value", "location"),
    [
        pytest.param(object(), r"\$", id="root"),
        pytest.param({"a": object()}, r"\$\.a", id="dict-value"),
        pytest.param([1, object()], r"\$\[1\]", id="list-item"),
        pytest.param(
            {"a": {"items": [1, 2, object()]}}, r"\$\.a\.items\[2\]", id="deep"
        ),
        pytest.param(Point(1, object()), r"\$\.y", id="dataclass-field"),  # type: ignore[arg-type]
    ],
)
def test_to_jsonable_error_says_where(value: object, location: str) -> None:
    with pytest.raises(ConversionError) as excinfo:
        to_jsonable(value)
    _assert_location(str(excinfo.value), location)
    assert "object" in str(excinfo.value)


# --- Cycles ---------------------------------------------------------------------------


def _self_list() -> list[Any]:
    items: list[Any] = [1]
    items.append(items)
    return items


def _self_dict() -> dict[str, Any]:
    data: dict[str, Any] = {"a": 1}
    data["self"] = data
    return data


def _dict_list_cycle() -> dict[str, Any]:
    data: dict[str, Any] = {"items": []}
    data["items"].append({"parent": data})
    return data


def _dataclass_cycle() -> Node:
    root = Node(1)
    root.children.append(Node(2, [root]))
    return root


@pytest.mark.parametrize(
    "make",
    [_self_list, _self_dict, _dict_list_cycle, _dataclass_cycle],
    ids=["list", "dict", "dict-list", "dataclass"],
)
def test_to_jsonable_cycle_raises_conversion_error(make: Any) -> None:
    # Not RecursionError: track the ids of the containers on the current path.
    with pytest.raises(ConversionError, match="circular"):
        to_jsonable(make())


def test_to_jsonable_shared_reference_is_not_a_cycle() -> None:
    # The same list twice, side by side, is fine: only a container that
    # contains itself is a cycle. A global "seen" set would get this wrong.
    shared = [1, 2]
    assert to_jsonable({"a": shared, "b": [shared, shared]}) == {
        "a": [1, 2],
        "b": [[1, 2], [1, 2]],
    }


# --- Inputs are never mutated ---------------------------------------------------------


def test_to_jsonable_does_not_mutate_input() -> None:
    data = {
        "set": {3, 1, 2},
        "tuple": (1, [2, 3]),
        "nested": {"list": [Color.RED, Point(1, 2)]},
        "when": datetime(2026, 12, 4, tzinfo=UTC),
    }
    before = copy.deepcopy(data)
    to_jsonable(data)
    assert data == before


# --- Output is valid JSON -------------------------------------------------------------

SAMPLES: list[object] = [
    None,
    {"a": [1, 2.5, "x", None, True]},
    {"when": datetime(2026, 12, 4, tzinfo=IST), "day": date(2026, 12, 4)},
    [Decimal("0.1"), uuid.UUID(int=1), PurePosixPath("a/b")],
    {Color.RED, Color.GREEN},
    Outer(
        Tagged("t", {Color.BLUE}, datetime(2026, 1, 1, tzinfo=UTC)),
        (Point(1, 2),),
    ),
    {"modes": [Mode.FAST, Priority.LOW, Corner.ORIGIN]},
]


@pytest.mark.parametrize("value", SAMPLES)
def test_to_jsonable_output_is_strict_json(value: object) -> None:
    result = to_jsonable(value)
    # allow_nan=False: valid JSON, not just what json.dumps accepts by default.
    text = json.dumps(result, allow_nan=False)
    assert json.loads(text) == result


@pytest.mark.parametrize("value", SAMPLES)
def test_to_jsonable_is_idempotent(value: object) -> None:
    once = to_jsonable(value)
    assert to_jsonable(once) == once


# --- Static types (checked by mypy, no-ops at runtime) --------------------------------


def test_to_jsonable_return_type() -> None:
    assert_type(to_jsonable({"a": 1}), JSONValue)
