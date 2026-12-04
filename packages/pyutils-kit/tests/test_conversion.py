"""Tests for to_bool and to_int (src/pyutils_kit/_conversion.py).

These tests are the contract from DESIGN.md. Error rule (DESIGN.md, decision 2):
bad *data* raises ConversionError; API *misuse* raises a built-in TypeError.
"""

import math
from decimal import Decimal
from fractions import Fraction
from typing import assert_type

import pytest

from pyutils_kit import ConversionError, PyutilsKitError, to_bool, to_int

# --- ConversionError -----------------------------------------------------------


def test_conversion_error_is_a_library_error_and_a_value_error() -> None:
    # Callers can catch it as either; existing `except ValueError` keeps working.
    assert issubclass(ConversionError, PyutilsKitError)
    assert issubclass(ConversionError, ValueError)


# --- to_bool: accepted values ----------------------------------------------------


@pytest.mark.parametrize(
    "value",
    ["true", "yes", "on", "1", "TRUE", "True", "Yes", "ON", " true ", "yes\n"],
)
def test_to_bool_true_strings(value: str) -> None:
    assert to_bool(value) is True


@pytest.mark.parametrize(
    "value",
    ["false", "no", "off", "0", "FALSE", "False", "No", "OFF", " false ", "0\n"],
)
def test_to_bool_false_strings(value: str) -> None:
    assert to_bool(value) is False


@pytest.mark.parametrize(("value", "expected"), [(True, True), (False, False)])
def test_to_bool_passes_bools_through(value: bool, expected: bool) -> None:
    assert to_bool(value) is expected


@pytest.mark.parametrize(("value", "expected"), [(1, True), (0, False)])
def test_to_bool_accepts_one_and_zero(value: int, expected: bool) -> None:
    assert to_bool(value) is expected


# --- to_bool: rejected data ------------------------------------------------------


@pytest.mark.parametrize(
    "value",
    [
        pytest.param("maybe", id="unknown-word"),
        pytest.param("", id="empty"),
        pytest.param("   ", id="whitespace-only"),
        pytest.param("y", id="single-letter-y"),  # strtobool accepted it; we don't
        pytest.param("t", id="single-letter-t"),
        pytest.param("truee", id="typo"),
        pytest.param("2", id="digit-two"),
        pytest.param("1.0", id="float-string"),
        pytest.param(2, id="int-two"),
        pytest.param(-1, id="int-negative"),
    ],
)
def test_to_bool_rejects_unknown_values(value: str | int) -> None:
    with pytest.raises(ConversionError):
        to_bool(value)


def test_to_bool_error_message_shows_the_value() -> None:
    with pytest.raises(ConversionError, match="maybe"):
        to_bool("maybe")


# --- to_bool: API misuse ---------------------------------------------------------


@pytest.mark.parametrize(
    "value",
    [
        pytest.param(None, id="none"),
        pytest.param(1.0, id="float"),
        pytest.param(b"true", id="bytes"),
        pytest.param(["true"], id="list"),
    ],
)
def test_to_bool_rejects_wrong_types_with_type_error(value: object) -> None:
    # The signature only allows str | int | bool, so anything else is a
    # programming error: TypeError, not ConversionError.
    with pytest.raises(TypeError):
        to_bool(value)  # type: ignore[arg-type]


# --- to_int: accepted values -----------------------------------------------------


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        pytest.param(42, 42, id="int"),
        pytest.param(0, 0, id="zero"),
        pytest.param(-7, -7, id="negative-int"),
        pytest.param(10**30, 10**30, id="big-int"),
        pytest.param("42", 42, id="str"),
        pytest.param("-7", -7, id="negative-str"),
        pytest.param("+7", 7, id="plus-sign"),
        pytest.param(" 42\n", 42, id="surrounding-whitespace"),
        pytest.param("007", 7, id="leading-zeros"),
        pytest.param(3.0, 3, id="integral-float"),
        pytest.param(-0.0, 0, id="negative-zero-float"),
    ],
)
def test_to_int_converts(value: object, expected: int) -> None:
    result = to_int(value)
    assert result == expected
    assert type(result) is int


# --- to_int: rejected data -------------------------------------------------------


@pytest.mark.parametrize(
    "value",
    [
        pytest.param("1.5", id="decimal-string"),  # never silently truncate
        pytest.param("1.0", id="integral-decimal-string"),
        pytest.param("1e3", id="exponent-string"),
        pytest.param("0x10", id="hex-string"),
        pytest.param("abc", id="letters"),
        pytest.param("", id="empty"),
        pytest.param("  ", id="whitespace-only"),
        pytest.param("4 2", id="inner-space"),
        # int() accepts these strings, but to_int must not: a config value
        # like "1_000" is far more likely a typo than intended syntax.
        pytest.param("1_000", id="underscore-separator"),
        pytest.param("-1_000", id="negative-underscore-separator"),
        pytest.param("\u0664\u0662", id="arabic-indic-digits"),
        pytest.param("\uff14\uff12", id="fullwidth-digits"),
        # int() truncates these silently. Only int, float and str are
        # accepted, even when the value is a whole number.
        pytest.param(Decimal("3.5"), id="decimal"),
        pytest.param(Decimal("3"), id="integral-decimal"),
        pytest.param(Fraction(7, 2), id="fraction"),
        pytest.param(Fraction(4, 1), id="integral-fraction"),
        pytest.param(1.5, id="non-integral-float"),
        pytest.param(math.nan, id="nan"),
        pytest.param(math.inf, id="inf"),
        pytest.param(True, id="bool-true"),  # bool is an int subclass: reject it
        pytest.param(False, id="bool-false"),
        pytest.param(None, id="none"),
        pytest.param([1], id="list"),
        pytest.param(b"1", id="bytes"),
    ],
)
def test_to_int_rejects_bad_data(value: object) -> None:
    # `value` is typed `object`, so every input is valid *data*: failures
    # are ConversionError, never TypeError.
    with pytest.raises(ConversionError):
        to_int(value)


def test_to_int_error_message_shows_the_value() -> None:
    with pytest.raises(ConversionError, match="abc"):
        to_int("abc")


def test_to_int_chains_the_original_exception() -> None:
    # `raise ConversionError(...) from exc` keeps the root cause in tracebacks.
    with pytest.raises(ConversionError) as excinfo:
        to_int("abc")
    assert isinstance(excinfo.value.__cause__, ValueError)


# --- to_int: default -------------------------------------------------------------


@pytest.mark.parametrize("bad", ["abc", "1.5", True, None, math.nan])
def test_to_int_returns_default_instead_of_raising(bad: object) -> None:
    assert to_int(bad, default=-1) == -1


def test_to_int_default_none_is_a_real_default() -> None:
    # The reason for the MISSING sentinel: None must be usable as a default.
    assert to_int("abc", default=None) is None


def test_to_int_ignores_default_when_conversion_succeeds() -> None:
    assert to_int("12", default=0) == 12
    assert to_int("12", default=None) == 12


# --- to_int: static types (checked by mypy, no-ops at runtime) ---------------------


def test_to_int_overloads() -> None:
    assert_type(to_int("1"), int)
    assert_type(to_int("1", default=0), int)
    assert_type(to_int("1", default=None), int | None)
