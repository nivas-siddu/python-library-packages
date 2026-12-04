"""Strict conversion of loosely typed values, such as config strings, to bool and int.

Both functions refuse to guess: a value that is not clearly a bool or a whole
number raises :class:`~pyutils_kit.exceptions.ConversionError` rather than
being coerced into a plausible-looking wrong answer.
"""

from enum import Enum
from typing import Final, overload

from pyutils_kit.exceptions import ConversionError

_TRUE_STRINGS: Final = frozenset({"true", "yes", "on", "1"})
_FALSE_STRINGS: Final = frozenset({"false", "no", "off", "0"})


class _Missing(Enum):
    """Type of the sentinel that marks "no default given" in :func:`to_int`.

    A one-member enum, unlike a bare ``object()``, lets mypy narrow
    ``default is _MISSING`` and so tell it apart from ``default=None``.
    """

    MISSING = "MISSING"


_MISSING: Final = _Missing.MISSING


def to_bool(value: str | int | bool) -> bool:
    """Convert a config-style value to a bool.

    Accepts ``true``/``yes``/``on``/``1`` and ``false``/``no``/``off``/``0``,
    case-insensitively and ignoring surrounding whitespace, the ints ``1`` and
    ``0``, and bools, which are returned unchanged.

    Args:
        value: The value to convert.

    Returns:
        The converted bool.

    Raises:
        ConversionError: ``value`` is a str or int that does not name a bool,
            such as ``"maybe"``, ``"y"`` or ``2``.
        TypeError: ``value`` is not a str, int or bool.

    Examples:
        >>> to_bool(" Yes ")
        True
        >>> to_bool(0)
        False
    """
    # bool first: it is a subclass of int.
    if isinstance(value, bool):
        return value
    if isinstance(value, int):
        if value in (0, 1):
            return value == 1
        raise ConversionError(f"cannot convert {value!r} to bool: expected 0 or 1")
    if isinstance(value, str):
        normalized = value.strip().lower()
        if normalized in _TRUE_STRINGS:
            return True
        if normalized in _FALSE_STRINGS:
            return False
        raise ConversionError(
            f"cannot convert {value!r} to bool: expected one of "
            "true/false, yes/no, on/off, 1/0"
        )
    # Unreachable for type-checked callers; guards untyped ones (including
    # float, which would otherwise slip through `value in (0, 1)`).
    raise TypeError(f"to_bool() expects str, int or bool, not {type(value).__name__}")


@overload
def to_int(value: object) -> int: ...
@overload
def to_int(value: object, default: int) -> int: ...
@overload
def to_int(value: object, default: int | None) -> int | None: ...
def to_int(value: object, default: int | _Missing | None = _MISSING) -> int | None:
    """Convert a value to an int without ever truncating or guessing.

    Accepts ints, floats that are whole numbers, and strings of ASCII digits
    with an optional sign and surrounding whitespace. Everything else is bad
    data, including bools, ``"1.5"``, ``"1_000"``, non-ASCII digits, and
    ``Decimal`` or ``Fraction`` values.

    Args:
        value: The value to convert. Any type is allowed; unsupported types
            are treated as bad data.
        default: Returned instead of raising when ``value`` cannot be
            converted. ``None`` is a valid default.

    Returns:
        The converted int, or ``default`` if conversion failed and a default
        was given.

    Raises:
        ConversionError: ``value`` cannot be converted and no ``default``
            was given.

    Examples:
        >>> to_int(" 42 ")
        42
        >>> to_int("1.5", default=None) is None
        True
    """
    try:
        return _convert_to_int(value)
    except ConversionError:
        if default is _MISSING:
            raise
        return default


def _convert_to_int(value: object) -> int:
    """Convert ``value`` to an int, or raise ConversionError."""
    # bool first: it is a subclass of int, and to_int(True) == 1 would hide bugs.
    if isinstance(value, bool):
        raise ConversionError(f"cannot convert {value!r} to int: bools are rejected")
    if isinstance(value, int):
        return int(value)  # plain int, even for subclasses such as IntEnum
    if isinstance(value, float):
        # is_integer() is False for NaN and infinity too.
        if value.is_integer():
            return int(value)
        raise ConversionError(f"cannot convert {value!r} to int: not a whole number")
    if isinstance(value, str):
        return _parse_int_string(value)
    raise ConversionError(
        f"cannot convert {type(value).__name__} {value!r} to int: "
        "expected int, float or str"
    )


def _parse_int_string(value: str) -> int:
    """Parse a base-10 integer string of ASCII digits."""
    text = value.strip()
    # int() accepts "1_000" and non-ASCII digits such as "٤٢"; we do not.
    if not text.isascii() or "_" in text:
        raise ConversionError(
            f"cannot convert {value!r} to int: expected ASCII digits "
            "with an optional sign"
        )
    try:
        return int(text)
    except ValueError as exc:
        raise ConversionError(
            f"cannot convert {value!r} to int: not a whole number"
        ) from exc
