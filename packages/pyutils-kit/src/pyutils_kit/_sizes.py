"""Format byte counts for people, and parse them back.

Decimal (SI) units are the default: kB, MB, ... in powers of 1000, as macOS
Finder and disk vendors use. Binary (IEC) units, KiB, MiB, ... in powers of
1024, are opt-in when formatting and selected by the ``i`` when parsing.
"""

import re
from fractions import Fraction
from typing import Final

from pyutils_kit.exceptions import ConversionError

_DECIMAL_UNITS: Final = ("B", "kB", "MB", "GB", "TB", "PB", "EB", "ZB", "YB")
_BINARY_UNITS: Final = ("B", "KiB", "MiB", "GiB", "TiB", "PiB", "EiB", "ZiB", "YiB")

# Lowercased unit -> bytes. "" (no unit) means bytes.
_UNIT_SIZES: Final[dict[str, int]] = {
    "": 1,
    **{unit.lower(): 1000**power for power, unit in enumerate(_DECIMAL_UNITS)},
    **{unit.lower(): 1024**power for power, unit in enumerate(_BINARY_UNITS)},
}

# An unsigned ASCII decimal number, optional whitespace, then letters for the
# unit. Matched against the stripped, lowercased input. re.ASCII keeps \s and
# [a-z] from matching non-ASCII characters.
_SIZE_PATTERN: Final = re.compile(r"([0-9]+(?:\.[0-9]+)?)\s*([a-z]*)", re.ASCII)


def format_bytes(size: int, *, binary: bool = False, precision: int = 1) -> str:
    """Format a byte count as a short human-readable string.

    The unit is chosen *after* rounding, so a value that rounds up to 1000
    (or 1024) of one unit is shown as 1 of the next: ``999_999`` gives
    ``"1.0 MB"``, never ``"1000.0 kB"``. Whole bytes are shown without
    decimals. Values beyond the largest unit (YB or YiB) stay in it.

    Args:
        size: Number of bytes. Must be a non-negative ``int``.
        binary: Use binary units (KiB, MiB, ...; powers of 1024) instead of
            decimal units (kB, MB, ...; powers of 1000).
        precision: Digits after the decimal point for units above bytes.

    Returns:
        The formatted size, such as ``"1.5 kB"``.

    Raises:
        TypeError: ``size`` is not an ``int``, or is a ``bool``.
        ValueError: ``size`` or ``precision`` is negative.

    Examples:
        >>> format_bytes(1500)
        '1.5 kB'
        >>> format_bytes(1_048_575, binary=True)
        '1.0 MiB'
    """
    # bool first: it is a subclass of int.
    if isinstance(size, bool) or not isinstance(size, int):
        raise TypeError(f"size must be an int, not {type(size).__name__}")
    if size < 0:
        raise ValueError(f"size must be non-negative, got {size}")
    if precision < 0:
        raise ValueError(f"precision must be non-negative, got {precision}")

    base = 1024 if binary else 1000
    units = _BINARY_UNITS if binary else _DECIMAL_UNITS
    largest = len(units) - 1

    power = 0
    while power < largest and size >= base ** (power + 1):
        power += 1
    if power == 0:
        return f"{size} B"

    shown = f"{size / base**power:.{precision}f}"
    if float(shown) >= base and power < largest:
        # Rounding reached the next unit, e.g. 999.95 kB -> "1000.0".
        power += 1
        shown = f"{size / base**power:.{precision}f}"
    return f"{shown} {units[power]}"


def parse_bytes(text: str) -> int:
    """Parse a human-readable size, such as ``"1.5 GiB"``, into bytes.

    Accepts a non-negative number (a fraction is allowed; an exponent, a sign
    or ``_`` separators are not), optional whitespace, and an optional unit.
    Units are case-insensitive, and only the ``i`` selects binary units, so
    ``"KB"`` means 1000 bytes. A bare prefix such as ``"10K"`` is rejected as
    ambiguous. Arithmetic is exact, and the result is rounded to the nearest
    byte (ties to even), so ``parse_bytes`` inverts :func:`format_bytes`.

    Args:
        text: The size to parse.

    Returns:
        The size in bytes.

    Raises:
        ConversionError: ``text`` is not a valid size.
        TypeError: ``text`` is not a ``str``.

    Examples:
        >>> parse_bytes("1.5 GiB")
        1610612736
        >>> parse_bytes("10MB")
        10000000
    """
    if not isinstance(text, str):
        raise TypeError(f"text must be a str, not {type(text).__name__}")

    match = _SIZE_PATTERN.fullmatch(text.strip().lower())
    if match is None:
        raise ConversionError(
            f"cannot parse {text!r} as a size: expected a number and an "
            "optional unit, such as '512', '10 MB' or '1.5 GiB'"
        )
    number, unit = match.groups()
    unit_size = _UNIT_SIZES.get(unit)
    if unit_size is None:
        raise ConversionError(
            f"cannot parse {text!r} as a size: unknown unit {unit!r}; "
            "use B, kB, MB, ... YB or KiB, MiB, ... YiB"
        )
    # Fraction, not float or Decimal: exact at any size, with no context
    # precision to run out of.
    return round(Fraction(number) * unit_size)
