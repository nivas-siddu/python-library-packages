"""Convert Python objects into values that serialize as strict JSON."""

import dataclasses
import math
from collections.abc import Iterator, Mapping, Sequence, Set
from contextlib import contextmanager
from datetime import date, datetime, time
from decimal import Decimal
from enum import Enum
from pathlib import PurePath
from typing import Any, TypeAlias, cast
from uuid import UUID

from pyutils_kit.exceptions import ConversionError

JSONValue: TypeAlias = (
    bool | int | float | str | list["JSONValue"] | dict[str, "JSONValue"] | None
)
"""A value that ``json.dumps`` accepts without a custom encoder."""

# Sequences with no single obvious JSON form; to_jsonable leaves them to the
# caller. str is handled before sequences are.
_BINARY_TYPES = (bytes, bytearray, memoryview)


def to_jsonable(obj: object) -> JSONValue:
    """Recursively convert ``obj`` into a value that is valid JSON.

    The result passes ``json.dumps(result, allow_nan=False)`` without a
    custom encoder. Conversions:

    - ``None``, ``bool``, ``int``, ``float`` and ``str`` are kept.
    - ``datetime``, ``date`` and ``time`` become ISO 8601 strings. A
      ``datetime`` must have a timezone; a ``time`` need not.
    - ``Decimal`` becomes a string with its exact digits, never a float.
    - ``UUID`` and paths become strings.
    - An ``Enum`` becomes its value, converted in turn.
    - A dataclass instance becomes a dict of its fields.
    - A mapping becomes a dict; its keys must be strings.
    - A list, tuple or other sequence becomes a list.
    - A set or frozenset becomes a list, sorted when its converted values
      can be compared.

    The input is never modified, and every container in the result is new.

    Args:
        obj: The object to convert.

    Returns:
        The JSON-compatible value.

    Raises:
        ConversionError: ``obj`` contains something with no JSON form: an
            unsupported type (such as ``bytes`` or ``timedelta``), a mapping
            key that is not a string, a datetime without a timezone, NaN or
            infinity, or a reference cycle. The message names the problem's
            location, such as ``$.a.items[2]``.

    Examples:
        >>> from decimal import Decimal
        >>> to_jsonable({"price": Decimal("0.10"), "tags": {"b", "a"}})
        {'price': '0.10', 'tags': ['a', 'b']}
    """
    return _convert(obj, "$", set())


def _convert(obj: object, path: str, active: set[int]) -> JSONValue:
    """Convert ``obj``, found at ``path``; ``active`` holds ids on the path."""
    # Enum first: IntEnum and StrEnum are also int and str.
    if isinstance(obj, Enum):
        return _convert(obj.value, path, active)
    if obj is None or isinstance(obj, bool):
        return obj
    if isinstance(obj, str):
        return str(obj)
    if isinstance(obj, int):
        return int(obj)
    if isinstance(obj, float):
        if not math.isfinite(obj):
            raise ConversionError(
                f"cannot convert {obj!r} at {path} to JSON: NaN and infinity "
                "are not valid JSON"
            )
        return float(obj)
    # datetime before date: it is a subclass of date.
    if isinstance(obj, datetime):
        if obj.utcoffset() is None:
            raise ConversionError(
                f"cannot convert {obj!r} at {path} to JSON: it has no timezone; "
                "attach one with .replace(tzinfo=...)"
            )
        return obj.isoformat()
    if isinstance(obj, date | time):
        return obj.isoformat()
    if isinstance(obj, Decimal):
        if not obj.is_finite():
            raise ConversionError(
                f"cannot convert {obj!r} at {path} to JSON: NaN and infinity "
                "are not valid JSON"
            )
        return str(obj)
    if isinstance(obj, UUID | PurePath):
        return str(obj)
    if isinstance(obj, Mapping):
        with _visiting(obj, path, active):
            return _convert_mapping(obj, path, active)
    # is_dataclass is also True for a dataclass class; only instances convert.
    if dataclasses.is_dataclass(obj) and not isinstance(obj, type):
        with _visiting(obj, path, active):
            return {
                f.name: _convert(getattr(obj, f.name), f"{path}.{f.name}", active)
                for f in dataclasses.fields(obj)
            }
    if isinstance(obj, Set):
        with _visiting(obj, path, active):
            # A set has no positions, so every element is reported as [*].
            items = [_convert(item, f"{path}[*]", active) for item in obj]
            return _sorted_if_possible(items)
    if isinstance(obj, Sequence) and not isinstance(obj, _BINARY_TYPES):
        with _visiting(obj, path, active):
            return [
                _convert(item, f"{path}[{index}]", active)
                for index, item in enumerate(obj)
            ]
    raise ConversionError(
        f"cannot convert {type(obj).__name__} at {path} to JSON: unsupported type"
    )


def _convert_mapping(
    mapping: Mapping[Any, Any], path: str, active: set[int]
) -> dict[str, JSONValue]:
    """Convert a mapping whose keys must all be strings."""
    result: dict[str, JSONValue] = {}
    for key, value in mapping.items():
        # json.dumps would silently turn 1 into "1"; refuse instead.
        if not isinstance(key, str):
            raise ConversionError(
                f"cannot convert mapping at {path} to JSON: key {key!r} is a "
                f"{type(key).__name__}, not a str"
            )
        result[str(key)] = _convert(value, f"{path}.{key}", active)
    return result


def _sorted_if_possible(items: list[JSONValue]) -> list[JSONValue]:
    """Return ``items`` sorted, or unchanged if they cannot be compared."""
    try:
        return sorted(cast("list[Any]", items))
    except TypeError:
        return items


@contextmanager
def _visiting(container: object, path: str, active: set[int]) -> Iterator[None]:
    """Mark ``container`` as on the current path while converting it.

    Only containers on the current path are tracked, not every container seen
    so far, so the same object appearing twice without a cycle is fine.
    """
    if id(container) in active:
        raise ConversionError(
            f"cannot convert {type(container).__name__} at {path} to JSON: "
            "circular reference"
        )
    active.add(id(container))
    try:
        yield
    finally:
        active.discard(id(container))
