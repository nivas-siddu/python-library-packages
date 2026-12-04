"""Tests for format_bytes and parse_bytes (src/pyutils_kit/_sizes.py).

These tests are the contract from DESIGN.md. Error rule (DESIGN.md, decision 2):
bad *data* raises ConversionError; API *misuse* raises a built-in error.

Units: decimal (SI) is the default: B, kB, MB, ... YB, powers of 1000.
binary=True gives IEC units: B, KiB, MiB, ... YiB, powers of 1024. YB / YiB is
the largest unit; bigger values stay in it ("1000.0 YB") rather than failing.
"""

import pytest

from pyutils_kit import ConversionError, format_bytes, parse_bytes

KB, MB, GB, TB, PB, EB, ZB, YB = (1000**i for i in range(1, 9))
KIB, MIB, GIB, TIB, PIB, EIB, ZIB, YIB = (1024**i for i in range(1, 9))


# --- format_bytes: decimal (default) --------------------------------------------------


@pytest.mark.parametrize(
    ("size", "expected"),
    [
        pytest.param(0, "0 B", id="zero"),
        pytest.param(1, "1 B", id="one"),
        pytest.param(999, "999 B", id="largest-bytes"),  # bytes have no decimals
        pytest.param(1000, "1.0 kB", id="one-kilobyte"),
        pytest.param(1023, "1.0 kB", id="1023-is-decimal-kb"),
        pytest.param(1500, "1.5 kB", id="design-example"),
        pytest.param(999_949, "999.9 kB", id="just-below-mb"),
        pytest.param(MB, "1.0 MB", id="mb"),
        pytest.param(1_234_567, "1.2 MB", id="mb-rounded"),
        pytest.param(GB, "1.0 GB", id="gb"),
        pytest.param(TB, "1.0 TB", id="tb"),
        pytest.param(PB, "1.0 PB", id="pb"),
        pytest.param(EB, "1.0 EB", id="eb"),
        pytest.param(ZB, "1.0 ZB", id="zb"),
        pytest.param(YB, "1.0 YB", id="yb"),
        pytest.param(1000 * YB, "1000.0 YB", id="beyond-largest-unit"),
    ],
)
def test_format_bytes_decimal(size: int, expected: str) -> None:
    assert format_bytes(size) == expected


# --- format_bytes: binary -------------------------------------------------------------


@pytest.mark.parametrize(
    ("size", "expected"),
    [
        pytest.param(0, "0 B", id="zero"),
        pytest.param(1023, "1023 B", id="largest-bytes"),
        pytest.param(KIB, "1.0 KiB", id="kib"),
        pytest.param(1536, "1.5 KiB", id="design-example"),
        pytest.param(1126, "1.1 KiB", id="non-exact"),
        pytest.param(MIB, "1.0 MiB", id="mib"),
        pytest.param(GIB, "1.0 GiB", id="gib"),
        pytest.param(TIB, "1.0 TiB", id="tib"),
        pytest.param(PIB, "1.0 PiB", id="pib"),
        pytest.param(EIB, "1.0 EiB", id="eib"),
        pytest.param(ZIB, "1.0 ZiB", id="zib"),
        pytest.param(YIB, "1.0 YiB", id="yib"),
        pytest.param(1024 * YIB, "1024.0 YiB", id="beyond-largest-unit"),
    ],
)
def test_format_bytes_binary(size: int, expected: str) -> None:
    assert format_bytes(size, binary=True) == expected


# --- format_bytes: rounding at unit boundaries ----------------------------------------
# A value that *rounds* up to 1000 (or 1024) of one unit must be shown as 1 of
# the next unit. Choosing the unit before rounding gives "1000.0 kB".


@pytest.mark.parametrize(
    ("size", "binary", "precision", "expected"),
    [
        pytest.param(1_048_575, True, 1, "1.0 MiB", id="design-example"),
        pytest.param(999_999, False, 1, "1.0 MB", id="decimal"),
        pytest.param(GIB - 1, True, 1, "1.0 GiB", id="binary-gib"),
        pytest.param(GB - 1, False, 1, "1.0 GB", id="decimal-gb"),
        # The boundary depends on precision: more digits, later promotion.
        pytest.param(1_048_570, True, 2, "1023.99 KiB", id="precision-2-stays"),
        pytest.param(1_048_575, True, 2, "1.00 MiB", id="precision-2-promotes"),
        pytest.param(999_400, False, 0, "999 kB", id="precision-0-stays"),
        pytest.param(999_600, False, 0, "1 MB", id="precision-0-promotes"),
    ],
)
def test_format_bytes_promotes_when_rounding_reaches_next_unit(
    size: int, binary: bool, precision: int, expected: str
) -> None:
    assert format_bytes(size, binary=binary, precision=precision) == expected


# --- format_bytes: precision ----------------------------------------------------------


@pytest.mark.parametrize(
    ("size", "precision", "expected"),
    [
        pytest.param(1_234_567, 0, "1 MB", id="zero"),
        pytest.param(1_234_567, 2, "1.23 MB", id="two"),
        pytest.param(1_234_567, 3, "1.235 MB", id="three"),
        pytest.param(MB, 2, "1.00 MB", id="keeps-trailing-zeros"),
        pytest.param(500, 2, "500 B", id="not-applied-to-bytes"),
    ],
)
def test_format_bytes_precision(size: int, precision: int, expected: str) -> None:
    assert format_bytes(size, precision=precision) == expected


# --- format_bytes: API misuse ---------------------------------------------------------


def test_format_bytes_rejects_negative_size() -> None:
    # A negative size is a caller bug, not bad data: plain ValueError.
    with pytest.raises(ValueError, match="-1") as excinfo:
        format_bytes(-1)
    assert not isinstance(excinfo.value, ConversionError)


def test_format_bytes_rejects_negative_precision() -> None:
    with pytest.raises(ValueError, match="precision"):
        format_bytes(1500, precision=-1)


@pytest.mark.parametrize(
    "size",
    [
        pytest.param(True, id="bool-true"),  # bool is an int subclass: reject it
        pytest.param(False, id="bool-false"),
        pytest.param(1500.0, id="float"),
        pytest.param("1500", id="str"),
        pytest.param(None, id="none"),
    ],
)
def test_format_bytes_rejects_wrong_types_with_type_error(size: object) -> None:
    with pytest.raises(TypeError):
        format_bytes(size)  # type: ignore[arg-type]


# --- parse_bytes: accepted values -----------------------------------------------------


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        pytest.param("0", 0, id="zero"),
        pytest.param("512", 512, id="bare-number-is-bytes"),
        pytest.param("512 B", 512, id="bytes"),
        pytest.param("1 kB", KB, id="kb"),
        pytest.param("1 MB", MB, id="mb"),
        pytest.param("1 GB", GB, id="gb"),
        pytest.param("1 TB", TB, id="tb"),
        pytest.param("1 PB", PB, id="pb"),
        pytest.param("1 EB", EB, id="eb"),
        pytest.param("1 ZB", ZB, id="zb"),
        pytest.param("1 YB", YB, id="yb"),
        pytest.param("1 KiB", KIB, id="kib"),
        pytest.param("1 MiB", MIB, id="mib"),
        pytest.param("1 GiB", GIB, id="gib"),
        pytest.param("1 TiB", TIB, id="tib"),
        pytest.param("1 PiB", PIB, id="pib"),
        pytest.param("1 EiB", EIB, id="eib"),
        pytest.param("1 ZiB", ZIB, id="zib"),
        pytest.param("1 YiB", YIB, id="yib"),
        pytest.param("1.5 GiB", 1_610_612_736, id="design-example-binary"),
        pytest.param("10MB", 10 * MB, id="design-example-no-space"),
        pytest.param("0.5 kB", 500, id="fraction"),
        pytest.param("1.1 KiB", 1126, id="rounds-to-nearest-byte"),  # 1126.4
    ],
)
def test_parse_bytes(text: str, expected: int) -> None:
    result = parse_bytes(text)
    assert result == expected
    assert type(result) is int


def test_parse_bytes_uses_exact_decimal_arithmetic() -> None:
    # float gives 1.5 * 10**24 == 1499999999999999974834176. Parse the number
    # with decimal.Decimal (or as an integer and a fraction), not float.
    assert parse_bytes("1.5 YB") == 1_500_000_000_000_000_000_000_000


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        pytest.param("10 mb", 10 * MB, id="lowercase"),
        pytest.param("10 MB", 10 * MB, id="uppercase"),
        # "KB" means 1000 here, not 1024 as in Windows Explorer: only the "i"
        # selects binary units. "Mb" (megabit, by convention) also means MB.
        pytest.param("10 KB", 10 * KB, id="uppercase-k-is-still-decimal"),
        pytest.param("10 Mb", 10 * MB, id="lowercase-b-is-still-bytes"),
        pytest.param("1.5 gib", 1_610_612_736, id="lowercase-binary"),
        pytest.param("1.5 GIB", 1_610_612_736, id="uppercase-binary"),
        pytest.param("512 b", 512, id="lowercase-bytes"),
    ],
)
def test_parse_bytes_is_case_insensitive(text: str, expected: int) -> None:
    assert parse_bytes(text) == expected


@pytest.mark.parametrize(
    "text",
    ["  10 MB  ", "\t10 MB\n", "10   MB", "10\tMB"],
)
def test_parse_bytes_tolerates_whitespace(text: str) -> None:
    assert parse_bytes(text) == 10 * MB


# --- parse_bytes: rejected data -------------------------------------------------------


@pytest.mark.parametrize(
    "text",
    [
        pytest.param("", id="empty"),
        pytest.param("   ", id="whitespace-only"),
        pytest.param("abc", id="letters"),
        pytest.param("MB", id="unit-without-number"),
        pytest.param("10 XB", id="unknown-unit"),
        pytest.param("10 MBs", id="unit-with-suffix"),
        pytest.param("10 bytes", id="spelled-out-unit"),
        # A bare prefix is ambiguous (1000 or 1024?), so it is rejected.
        pytest.param("10 K", id="bare-prefix-k"),
        pytest.param("10M", id="bare-prefix-m"),
        pytest.param("-1 MB", id="negative"),
        pytest.param("1.5.5 MB", id="two-decimal-points"),
        pytest.param("1,5 MB", id="decimal-comma"),
        pytest.param("1e3 MB", id="exponent"),
        pytest.param("inf MB", id="infinity"),
        pytest.param("nan", id="nan"),
        pytest.param("1_000 MB", id="underscore-separator"),  # as in to_int
        pytest.param("\u0661\u0660 MB", id="arabic-indic-digits"),
        pytest.param("10 M B", id="space-inside-unit"),
        pytest.param("MB 10", id="unit-first"),
    ],
)
def test_parse_bytes_rejects_bad_data(text: str) -> None:
    with pytest.raises(ConversionError):
        parse_bytes(text)


def test_parse_bytes_error_message_shows_the_input() -> None:
    with pytest.raises(ConversionError, match="10 XB"):
        parse_bytes("10 XB")


# --- parse_bytes: API misuse ----------------------------------------------------------


@pytest.mark.parametrize(
    "text",
    [
        pytest.param(512, id="int"),
        pytest.param(b"512 B", id="bytes"),
        pytest.param(None, id="none"),
    ],
)
def test_parse_bytes_rejects_wrong_types_with_type_error(text: object) -> None:
    with pytest.raises(TypeError):
        parse_bytes(text)  # type: ignore[arg-type]


# --- Round trip -----------------------------------------------------------------------

ROUND_TRIP_SIZES = [
    0,
    1,
    999,
    1000,
    1023,
    1024,
    1500,
    1536,
    999_949,
    999_999,
    1_048_575,
    1_234_567,
    GB,
    2**40 + 12_345,
    YB,
    YIB,
]


@pytest.mark.parametrize("binary", [False, True], ids=["decimal", "binary"])
@pytest.mark.parametrize("size", ROUND_TRIP_SIZES)
def test_round_trip_is_close(size: int, binary: bool) -> None:
    # With precision=1 the shown value is at least 1.0 of its unit and off by
    # at most 0.05 of it, so the round trip is within 5%.
    parsed = parse_bytes(format_bytes(size, binary=binary))
    assert abs(parsed - size) <= size * 0.05


@pytest.mark.parametrize("binary", [False, True], ids=["decimal", "binary"])
@pytest.mark.parametrize("size", [0, 1, 512, 999])
def test_round_trip_is_exact_below_one_kilobyte(size: int, binary: bool) -> None:
    assert parse_bytes(format_bytes(size, binary=binary)) == size


@pytest.mark.parametrize("binary", [False, True], ids=["decimal", "binary"])
def test_round_trip_tightens_with_precision(binary: bool) -> None:
    size = 1_234_567
    text = format_bytes(size, binary=binary, precision=4)
    assert abs(parse_bytes(text) - size) <= size * 0.0005
