"""Tests for mask_secret, redact and DEFAULT_SENSITIVE_KEYS (_redaction.py).

These tests are the contract from DESIGN.md. Secure defaults: the safe
behaviour needs no configuration, and revealing more is an explicit choice.
Neither function raises for bad *data*; API misuse raises ValueError/TypeError.
"""

import copy
from collections import OrderedDict
from dataclasses import dataclass
from types import MappingProxyType
from typing import Any

import pytest

from pyutils_kit import DEFAULT_SENSITIVE_KEYS, mask_secret, redact

API_KEY = "sk-proj-1234567890abcdefXYZ"  # 27 characters
SIXTEEN = "abcdefghijklmnop"

# --- mask_secret: defaults ------------------------------------------------------------


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        pytest.param("", "…", id="empty"),
        pytest.param("x", "…", id="one-character"),
        pytest.param(SIXTEEN[:15], "…", id="min-length-minus-one"),
        pytest.param(SIXTEEN, "ab…op", id="exactly-min-length"),
        pytest.param(API_KEY, "sk…YZ", id="long-api-key-shows-only-its-ends"),
    ],
)
def test_mask_secret_defaults(value: str, expected: str) -> None:
    assert mask_secret(value) == expected


def test_mask_secret_output_length_does_not_reveal_the_secret_length() -> None:
    # Every secret long enough to show its ends gives the same output length.
    lengths = {len(mask_secret("x" * n)) for n in range(16, 200)}
    assert lengths == {5}


def test_mask_secret_keeps_whitespace_and_unicode_as_is() -> None:
    # Characters are code points (len()); nothing is stripped.
    assert mask_secret(" " + "x" * 14 + " ") == " x…x "
    assert mask_secret("éé" + "x" * 12 + "àà") == "éé…àà"


# --- mask_secret: visible -------------------------------------------------------------


@pytest.mark.parametrize(
    ("visible", "expected"),
    [
        pytest.param(0, "…", id="zero-shows-nothing"),
        pytest.param(1, "s…", id="one-goes-to-the-start"),
        pytest.param(2, "s…Z", id="two"),
        # An odd count gives the extra character to the start, where prefixes
        # such as "sk-" or "ghp_" say what kind of key it is.
        pytest.param(5, "sk-…YZ", id="odd-extra-at-start"),
        pytest.param(6, "sk-…XYZ", id="six"),
    ],
)
def test_mask_secret_visible(visible: int, expected: str) -> None:
    assert mask_secret(API_KEY, visible=visible) == expected


@pytest.mark.parametrize(
    ("value", "visible", "expected"),
    [
        # Never more than len(value) // 4 characters, whatever `visible` says.
        pytest.param("x" * 8 + "y" * 12, 8, "xxx…yy", id="20-chars-caps-at-5"),
        pytest.param(SIXTEEN, 100, "ab…op", id="16-chars-caps-at-4"),
        pytest.param(API_KEY, 100, "sk-…XYZ", id="27-chars-caps-at-6"),
    ],
)
def test_mask_secret_never_reveals_more_than_a_quarter(
    value: str, visible: int, expected: str
) -> None:
    assert mask_secret(value, visible=visible) == expected


# --- mask_secret: min_length and mask -------------------------------------------------


@pytest.mark.parametrize(
    ("value", "min_length", "expected"),
    [
        pytest.param("abcdefg", 8, "…", id="below-custom-min-length"),
        # 8 characters may show 8 // 4 = 2, though visible is 4.
        pytest.param("abcdefgh", 8, "a…h", id="custom-min-length"),
        pytest.param("abc", 0, "…", id="zero-min-length-still-capped"),
        pytest.param("", 0, "…", id="zero-min-length-empty"),
    ],
)
def test_mask_secret_min_length(value: str, min_length: int, expected: str) -> None:
    assert mask_secret(value, min_length=min_length) == expected


@pytest.mark.parametrize(
    ("mask", "expected"),
    [
        pytest.param("***", "ab***op", id="stars"),
        pytest.param("[...]", "ab[...]op", id="brackets"),
        pytest.param("", "abop", id="empty"),
    ],
)
def test_mask_secret_custom_mask(mask: str, expected: str) -> None:
    assert mask_secret(SIXTEEN, mask=mask) == expected


def test_mask_secret_short_secret_returns_only_the_custom_mask() -> None:
    assert mask_secret("short", mask="***") == "***"


@pytest.mark.parametrize("length", range(41))
@pytest.mark.parametrize("visible", [0, 1, 2, 3, 4, 5, 8, 12])
@pytest.mark.parametrize("min_length", [0, 4, 16])
def test_mask_secret_invariants(length: int, visible: int, min_length: int) -> None:
    value = "".join(chr(ord("a") + i % 26) for i in range(length))
    result = mask_secret(value, visible=visible, min_length=min_length)
    start, sep, end = result.partition("…")
    assert sep == "…"
    shown = len(start) + len(end)
    assert shown <= visible
    assert shown <= length // 4
    if length < min_length:
        assert shown == 0
    assert value.startswith(start)
    assert value.endswith(end)
    assert len(start) - len(end) in (0, 1)


# --- mask_secret: API misuse ----------------------------------------------------------


@pytest.mark.parametrize(
    ("visible", "min_length", "name"),
    [
        pytest.param(-1, 16, "visible", id="negative-visible"),
        pytest.param(4, -1, "min_length", id="negative-min-length"),
    ],
)
def test_mask_secret_rejects_negative_arguments(
    visible: int, min_length: int, name: str
) -> None:
    with pytest.raises(ValueError, match=name):
        mask_secret(API_KEY, visible=visible, min_length=min_length)


@pytest.mark.parametrize(
    "value",
    [
        # None is a common "not configured" value; masking it would hide that
        # the caller passed the wrong thing.
        pytest.param(None, id="none"),
        pytest.param(b"sk-proj-1234567890", id="bytes"),
        pytest.param(1234567890123456, id="int"),
    ],
)
def test_mask_secret_rejects_non_str(value: object) -> None:
    with pytest.raises(TypeError):
        mask_secret(value)  # type: ignore[arg-type]


# --- DEFAULT_SENSITIVE_KEYS -----------------------------------------------------------


def test_default_sensitive_keys_is_a_frozenset() -> None:
    # Immutable, so no caller can weaken the defaults for everyone else.
    assert isinstance(DEFAULT_SENSITIVE_KEYS, frozenset)


@pytest.mark.parametrize(
    "key",
    [
        "password",
        "secret",
        "token",
        "api_key",
        "authorization",
        "access_token",
        "refresh_token",
        "client_secret",
        "private_key",
        "cookie",
        "set_cookie",
        "x_api_key",
    ],
)
def test_default_sensitive_keys_cover_common_names(key: str) -> None:
    assert key in DEFAULT_SENSITIVE_KEYS


def test_default_sensitive_keys_are_stored_normalized() -> None:
    # Lowercase, with "_" rather than "-", so they match after normalization.
    for key in DEFAULT_SENSITIVE_KEYS:
        assert key == key.lower().replace("-", "_"), key


# --- redact: matching -----------------------------------------------------------------


@pytest.mark.parametrize(
    "key",
    [
        pytest.param("password", id="exact"),
        pytest.param("Password", id="design-example-capitalized"),
        pytest.param("PASSWORD", id="uppercase"),
        pytest.param("api-key", id="design-example-hyphen"),
        pytest.param("API_KEY", id="uppercase-underscore"),
        pytest.param("Api-Key", id="mixed"),
        pytest.param("Authorization", id="http-header"),
        pytest.param("X-Api-Key", id="http-header-with-hyphens"),
        pytest.param("Set-Cookie", id="set-cookie"),
    ],
)
def test_redact_matches_after_normalization(key: str) -> None:
    assert redact({key: "s3cret", "user": "ana"}) == {key: "[REDACTED]", "user": "ana"}


@pytest.mark.parametrize(
    "key",
    [
        # Exact match only, no substring match, so these are kept.
        pytest.param("tokenizer", id="design-example"),
        pytest.param("token_count", id="token-prefix"),
        pytest.param("secretary", id="secret-prefix"),
        pytest.param("password_hint", id="password-prefix"),
        # The flip side: names that merely contain a sensitive word are not
        # redacted by default either. Pass them in `keys`.
        pytest.param("db_password", id="prefixed-password-not-matched"),
        pytest.param("github_token", id="prefixed-token-not-matched"),
        pytest.param("api key", id="space-is-not-a-separator"),
    ],
)
def test_redact_does_not_match_substrings(key: str) -> None:
    assert redact({key: "value"}) == {key: "value"}


def test_redact_custom_keys_replace_the_defaults() -> None:
    data = {"db_password": "x", "password": "y", "github-token": "z"}
    assert redact(data, keys={"db_password", "GitHub_Token"}) == {
        "db_password": "[REDACTED]",
        "password": "y",
        "github-token": "[REDACTED]",
    }


def test_redact_custom_keys_can_extend_the_defaults() -> None:
    data = {"db_password": "x", "password": "y"}
    keys = DEFAULT_SENSITIVE_KEYS | {"db_password"}
    assert redact(data, keys=keys) == {
        "db_password": "[REDACTED]",
        "password": "[REDACTED]",
    }


def test_redact_accepts_any_iterable_of_keys() -> None:
    data = {"a": 1, "b": 2}
    assert redact(data, keys=["a"]) == {"a": "[REDACTED]", "b": 2}
    assert redact(data, keys=(k for k in ["b"])) == {"a": 1, "b": "[REDACTED]"}


def test_redact_with_no_keys_redacts_nothing() -> None:
    data = {"password": "x"}
    assert redact(data, keys=[]) == data


def test_redact_custom_replacement() -> None:
    assert redact({"token": "abc"}, replacement="***") == {"token": "***"}


def test_redact_non_str_keys_are_kept() -> None:
    assert redact({1: "a", None: "b", ("password",): "c"}) == {
        1: "a",
        None: "b",
        ("password",): "c",
    }


# --- redact: values -------------------------------------------------------------------


@pytest.mark.parametrize(
    "value",
    [
        pytest.param(123456, id="int"),
        pytest.param(None, id="none"),  # even "no password set" is not shown
        pytest.param(True, id="bool"),
        pytest.param(["a", "b"], id="list"),
        pytest.param({"nested": "dict"}, id="dict"),
        pytest.param(b"bytes", id="bytes"),
    ],
)
def test_redact_replaces_non_str_values_too(value: object) -> None:
    assert redact({"secret": value}) == {"secret": "[REDACTED]"}


def test_redact_replaces_a_sensitive_subtree_without_looking_inside() -> None:
    data = {"credentials": {"user": "ana", "password": "x"}, "token": [{"a": 1}]}
    assert redact(data, keys={"credentials", "token"}) == {
        "credentials": "[REDACTED]",
        "token": "[REDACTED]",
    }


# --- redact: traversal ----------------------------------------------------------------


def test_redact_at_any_depth() -> None:
    data = {"a": {"b": {"c": {"password": "x", "keep": 1}}}}
    assert redact(data) == {"a": {"b": {"c": {"password": "[REDACTED]", "keep": 1}}}}


def test_redact_inside_lists_of_dicts() -> None:
    data = {
        "users": [
            {"name": "ana", "password": "x"},
            {"name": "bo", "tokens": [{"token": "t1"}, {"token": "t2"}]},
        ]
    }
    assert redact(data) == {
        "users": [
            {"name": "ana", "password": "[REDACTED]"},
            {
                "name": "bo",
                "tokens": [{"token": "[REDACTED]"}, {"token": "[REDACTED]"}],
            },
        ]
    }


@pytest.mark.parametrize(
    ("data", "expected"),
    [
        pytest.param([{"token": "x"}], [{"token": "[REDACTED]"}], id="list-at-top"),
        pytest.param(({"token": "x"},), ({"token": "[REDACTED]"},), id="tuple-kept"),
        pytest.param(
            [[{"token": "x"}]], [[{"token": "[REDACTED]"}]], id="nested-lists"
        ),
        pytest.param(
            OrderedDict(token="x"), {"token": "[REDACTED]"}, id="ordered-dict-to-dict"
        ),
        pytest.param(
            MappingProxyType({"token": "x"}),
            {"token": "[REDACTED]"},
            id="mapping-proxy-to-dict",
        ),
    ],
)
def test_redact_container_types(data: Any, expected: Any) -> None:
    result = redact(data)
    assert result == expected
    assert type(result) is type(expected)


@pytest.mark.parametrize(
    "data",
    [
        pytest.param("password", id="str"),
        pytest.param(42, id="int"),
        pytest.param(None, id="none"),
        pytest.param({"a", "b"}, id="set"),
    ],
)
def test_redact_leaves_other_values_unchanged(data: object) -> None:
    assert redact(data) == data


def test_redact_does_not_look_inside_other_objects() -> None:
    # Only mappings, lists and tuples are traversed. For a dataclass or other
    # object, convert it first: redact(to_jsonable(obj)).
    @dataclass
    class Config:
        password: str

    config = Config("x")
    assert redact({"config": config}) == {"config": config}
    assert config.password == "x"


# --- redact: inputs are never mutated -------------------------------------------------


def test_redact_does_not_mutate_input() -> None:
    data = {
        "password": "x",
        "nested": {"token": "y", "items": [{"secret": "z"}, ("keep",)]},
    }
    before = copy.deepcopy(data)
    redact(data)
    assert data == before


def test_redact_returns_new_containers_even_when_nothing_matches() -> None:
    data = {"a": {"b": [1, 2]}}
    result = redact(data)
    assert result == data
    assert result is not data
    assert result["a"] is not data["a"]
    assert result["a"]["b"] is not data["a"]["b"]


# --- redact: API misuse ---------------------------------------------------------------


def test_redact_rejects_a_single_string_as_keys() -> None:
    # keys="password" would be iterated as {"p", "a", "s", ...}: a bug that
    # would silently redact nothing useful. Pass {"password"} instead.
    with pytest.raises(TypeError, match="keys"):
        redact({"password": "x"}, keys="password")


@pytest.mark.parametrize(
    "keys",
    [
        pytest.param([1], id="int"),
        pytest.param([None], id="none"),
        pytest.param([b"password"], id="bytes"),
    ],
)
def test_redact_rejects_non_str_entries_in_keys(keys: list[object]) -> None:
    with pytest.raises(TypeError, match="keys"):
        redact({"password": "x"}, keys=keys)  # type: ignore[arg-type]
