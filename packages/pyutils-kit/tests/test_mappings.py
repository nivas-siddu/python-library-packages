"""Tests for get_in and deep_merge (src/pyutils_kit/_mappings.py).

These tests are the contract from DESIGN.md. Neither function raises for
missing *data*: get_in returns `default`, and deep_merge has no failing input.
API misuse (an empty path, a wrong argument type) raises ValueError/TypeError.
"""

import copy
from collections import OrderedDict, defaultdict
from types import MappingProxyType
from typing import Any

import pytest

from pyutils_kit import deep_merge, get_in

CONFIG: dict[str, Any] = {
    "db": {"host": "localhost", "port": 5432, "replicas": ["r1", "r2"]},
    "a": {"items": [{"id": 7}, {"id": 8}]},
    "a.b": {"c": "dotted-key"},
    "0": "string-key-zero",
    "empty": {},
    "none": None,
    "text": "hello",
}

# --- get_in: found --------------------------------------------------------------------


@pytest.mark.parametrize(
    ("path", "expected"),
    [
        pytest.param("db", CONFIG["db"], id="top-level"),
        pytest.param("db.host", "localhost", id="nested"),
        pytest.param("a.items.0.id", 7, id="design-example"),
        pytest.param("a.items.1.id", 8, id="second-item"),
        pytest.param("db.replicas.1", "r2", id="list-index-as-string"),
        pytest.param("0", "string-key-zero", id="digit-key-on-dict-is-a-key"),
        pytest.param("empty", {}, id="empty-dict-value"),
    ],
)
def test_get_in_dotted_path(path: str, expected: object) -> None:
    assert get_in(CONFIG, path) == expected


@pytest.mark.parametrize(
    ("path", "expected"),
    [
        pytest.param(["a.b", "c"], "dotted-key", id="key-containing-sep"),
        pytest.param(["a", "items", 0, "id"], 7, id="int-index"),
        pytest.param(["a", "items", "0", "id"], 7, id="str-index"),
        pytest.param(("db", "port"), 5432, id="tuple-path"),
    ],
)
def test_get_in_sequence_path(path: list[str | int], expected: object) -> None:
    assert get_in(CONFIG, path) == expected


def test_get_in_returns_the_value_itself_not_a_copy() -> None:
    assert get_in(CONFIG, "db") is CONFIG["db"]


def test_get_in_found_none_is_not_missing() -> None:
    # A key that exists with value None returns None, not the default.
    assert get_in(CONFIG, "none", default="fallback") is None


def test_get_in_custom_separator() -> None:
    assert get_in(CONFIG, "a/items/0/id", sep="/") == 7
    assert get_in(CONFIG, "a.b/c", sep="/") == "dotted-key"


@pytest.mark.parametrize(
    ("data", "path", "expected"),
    [
        pytest.param([{"id": 1}], "0.id", 1, id="list-at-top"),
        pytest.param(({"id": 1},), "0.id", 1, id="tuple-at-top"),
        pytest.param({"r": range(10)}, "r.3", 3, id="range-is-a-sequence"),
        pytest.param(MappingProxyType({"a": 1}), "a", 1, id="mapping-proxy"),
        pytest.param(OrderedDict(a={"b": 2}), "a.b", 2, id="ordered-dict"),
    ],
)
def test_get_in_any_mapping_or_sequence(data: Any, path: str, expected: object) -> None:
    assert get_in(data, path) == expected


# --- get_in: missing returns default --------------------------------------------------


@pytest.mark.parametrize(
    "path",
    [
        pytest.param("nope", id="missing-top-level-key"),
        pytest.param("db.nope", id="missing-nested-key"),
        pytest.param("db.replicas.2", id="index-out-of-range"),
        pytest.param("db.replicas.99", id="index-far-out-of-range"),
        # Negative indices are not supported: "-1" is not a valid index, so
        # an off-by-one in a computed path can't silently fetch the last item.
        pytest.param("db.replicas.-1", id="negative-index"),
        pytest.param("db.replicas.x", id="non-numeric-index"),
        pytest.param("db.replicas.+1", id="plus-sign-index"),
        pytest.param("db.replicas. 1", id="space-in-index"),
        pytest.param("db.replicas.1_0", id="underscore-index"),
        pytest.param("db.replicas.\u0661", id="non-ascii-digit-index"),
        pytest.param("db.host.x", id="through-a-str"),
        pytest.param("db.port.x", id="through-an-int"),
        pytest.param("none.x", id="through-none"),
        # Strings are sequences, but get_in never indexes into them.
        pytest.param("text.0", id="index-into-str"),
        pytest.param("a.b.c", id="dotted-key-needs-sequence-form"),
    ],
)
def test_get_in_missing_returns_default(path: str) -> None:
    assert get_in(CONFIG, path) is None
    assert get_in(CONFIG, path, "fallback") == "fallback"
    assert get_in(CONFIG, path, default="fallback") == "fallback"


@pytest.mark.parametrize(
    "path",
    [
        pytest.param(["db", "replicas", -1], id="negative-int"),
        pytest.param(["db", "replicas", 2], id="int-out-of-range"),
        pytest.param(["db", 0], id="int-on-a-dict-without-that-key"),
        pytest.param(["text", 0], id="int-into-str"),
    ],
)
def test_get_in_sequence_path_missing_returns_default(path: list[str | int]) -> None:
    assert get_in(CONFIG, path, default="fallback") == "fallback"


@pytest.mark.parametrize(
    ("data", "path"),
    [
        pytest.param("hello", "0", id="str-at-top"),
        pytest.param(b"hello", "0", id="bytes-at-top"),
        pytest.param({"b": bytearray(b"hi")}, "b.0", id="bytearray"),
    ],
)
def test_get_in_never_indexes_into_text_or_bytes(data: Any, path: str) -> None:
    assert get_in(data, path, default="fallback") == "fallback"


def test_get_in_does_not_insert_into_defaultdict() -> None:
    # d["missing"] would create the key. Look keys up without inserting.
    data: defaultdict[str, list[int]] = defaultdict(list)
    assert get_in(data, "missing", default="fallback") == "fallback"
    assert "missing" not in data


# --- get_in: API misuse ---------------------------------------------------------------


@pytest.mark.parametrize(
    "path",
    [
        pytest.param("", id="empty-string"),
        pytest.param([], id="empty-list"),
        pytest.param((), id="empty-tuple"),
        # An empty segment in a dotted path is a typo, not a lookup of "".
        pytest.param("a..b", id="double-sep"),
        pytest.param(".a", id="leading-sep"),
        pytest.param("a.", id="trailing-sep"),
    ],
)
def test_get_in_rejects_empty_paths_and_segments(path: str | list[str]) -> None:
    with pytest.raises(ValueError, match="path"):
        get_in(CONFIG, path)


def test_get_in_sequence_path_may_use_an_empty_key() -> None:
    # Only the dotted form rejects empty segments; "" is a legal dict key.
    assert get_in({"": {"x": 1}}, ["", "x"]) == 1


def test_get_in_rejects_empty_separator() -> None:
    with pytest.raises(ValueError, match="sep"):
        get_in(CONFIG, "db.host", sep="")


@pytest.mark.parametrize(
    "path",
    [
        pytest.param(0, id="int"),
        pytest.param(None, id="none"),
        pytest.param(b"db.host", id="bytes"),
        # bool is an int subclass: ["items", True] would mean index 1.
        pytest.param(["db", "replicas", True], id="bool-segment"),
        pytest.param(["db", 1.0], id="float-segment"),
        pytest.param(["db", None], id="none-segment"),
    ],
)
def test_get_in_rejects_wrong_path_types(path: object) -> None:
    with pytest.raises(TypeError):
        get_in(CONFIG, path)  # type: ignore[arg-type]


# --- deep_merge: merging --------------------------------------------------------------


def test_deep_merge_design_example() -> None:
    base = {"db": {"host": "localhost", "port": 5432}, "debug": False}
    override = {"db": {"host": "prod.example.com"}, "debug": True}
    assert deep_merge(base, override) == {
        "db": {"host": "prod.example.com", "port": 5432},
        "debug": True,
    }


def test_deep_merge_merges_at_every_depth() -> None:
    base = {"a": {"b": {"c": 1, "d": 2}, "e": 3}}
    override = {"a": {"b": {"c": 10, "f": 4}}}
    assert deep_merge(base, override) == {"a": {"b": {"c": 10, "d": 2, "f": 4}, "e": 3}}


@pytest.mark.parametrize(
    ("base", "override", "expected"),
    [
        pytest.param(
            {"x": [1, 2]}, {"x": [3]}, {"x": [3]}, id="lists-replaced-not-concatenated"
        ),
        pytest.param({"x": 1}, {"x": "one"}, {"x": "one"}, id="scalar-replaced"),
        pytest.param({"x": 1}, {"x": None}, {"x": None}, id="none-is-a-value"),
        pytest.param({"x": {1, 2}}, {"x": {3}}, {"x": {3}}, id="sets-replaced"),
        pytest.param({"x": {"a": 1}}, {"x": 5}, {"x": 5}, id="non-dict-replaces-dict"),
        pytest.param(
            {"x": 5}, {"x": {"a": 1}}, {"x": {"a": 1}}, id="dict-replaces-non-dict"
        ),
        pytest.param(
            {"x": [{"a": 1}]},
            {"x": [{"b": 2}]},
            {"x": [{"b": 2}]},
            id="dicts-inside-lists-not-merged",
        ),
        pytest.param(
            {"x": {"a": 1}}, {"x": {}}, {"x": {"a": 1}}, id="empty-dict-keeps"
        ),
    ],
)
def test_deep_merge_override_rules(
    base: dict[str, Any], override: dict[str, Any], expected: dict[str, Any]
) -> None:
    assert deep_merge(base, override) == expected


@pytest.mark.parametrize(
    ("base", "override", "expected"),
    [
        pytest.param({}, {}, {}, id="both-empty"),
        pytest.param({"a": 1}, {}, {"a": 1}, id="empty-override"),
        pytest.param({}, {"a": 1}, {"a": 1}, id="empty-base"),
        pytest.param({"a": 1}, {"b": 2}, {"a": 1, "b": 2}, id="disjoint"),
    ],
)
def test_deep_merge_simple_cases(
    base: dict[str, Any], override: dict[str, Any], expected: dict[str, Any]
) -> None:
    assert deep_merge(base, override) == expected


def test_deep_merge_key_order_is_base_then_new_override_keys() -> None:
    base = {"b": 1, "a": 2}
    override = {"c": 3, "a": 20}
    assert list(deep_merge(base, override)) == ["b", "a", "c"]


def test_deep_merge_accepts_any_mapping_and_returns_plain_dicts() -> None:
    base = MappingProxyType({"a": OrderedDict(x=1)})
    override = MappingProxyType({"a": MappingProxyType({"y": 2}), "b": {"z": 3}})
    result = deep_merge(base, override)
    assert result == {"a": {"x": 1, "y": 2}, "b": {"z": 3}}
    assert type(result) is dict
    assert type(result["a"]) is dict


# --- deep_merge: inputs are never mutated ---------------------------------------------


def test_deep_merge_mutates_neither_input() -> None:
    base = {"a": {"b": {"c": 1}}, "list": [1, 2], "only_base": {"x": 1}}
    override = {"a": {"b": {"d": 2}}, "list": [3], "only_override": {"y": 2}}
    base_before = copy.deepcopy(base)
    override_before = copy.deepcopy(override)

    deep_merge(base, override)

    assert base == base_before
    assert override == override_before


def test_deep_merge_returns_a_new_dict_even_when_nothing_changes() -> None:
    base = {"a": 1}
    result = deep_merge(base, {})
    assert result == base
    assert result is not base


@pytest.mark.parametrize("source", ["base", "override"])
def test_deep_merge_result_shares_no_dicts_with_inputs(source: str) -> None:
    # Every dict in the result is new, even one present on only one side, so
    # changing the result can never reach back into the inputs.
    nested = {"x": {"y": 1}}
    base: dict[str, Any] = {"n": nested} if source == "base" else {}
    override: dict[str, Any] = {"n": nested} if source == "override" else {}

    result = deep_merge(base, override)
    result["n"]["x"]["y"] = 99
    result["n"]["new"] = True

    assert nested == {"x": {"y": 1}}


def test_deep_merge_shares_non_dict_values() -> None:
    # Only dicts are copied. Other values, lists included, are placed in the
    # result as they are, not deep-copied.
    items = [1, 2]
    assert deep_merge({}, {"items": items})["items"] is items
    assert deep_merge({"items": items}, {})["items"] is items


# --- deep_merge: API misuse -----------------------------------------------------------


@pytest.mark.parametrize(
    ("base", "override"),
    [
        pytest.param([], {}, id="list-base"),
        pytest.param({}, [], id="list-override"),
        pytest.param(None, {}, id="none-base"),
        pytest.param({}, None, id="none-override"),
        pytest.param({}, [("a", 1)], id="pairs-are-not-a-mapping"),
    ],
)
def test_deep_merge_rejects_non_mappings(base: object, override: object) -> None:
    with pytest.raises(TypeError):
        deep_merge(base, override)  # type: ignore[arg-type]
