"""Tests for slugify and truncate (src/pyutils_kit/_text.py).

These tests are the contract from DESIGN.md. Both functions accept any text:
neither raises for bad *data*. API misuse (a bad separator or length, a
non-str argument) raises ValueError/TypeError.
"""

import re

import pytest

from pyutils_kit import slugify, truncate

# --- slugify: basics ------------------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        pytest.param("Hello World", "hello-world", id="simple"),
        pytest.param("Crème Brûlée", "creme-brulee", id="design-example"),
        pytest.param("naïve café", "naive-cafe", id="accents"),
        pytest.param("Python 3.12", "python-3-12", id="digits-kept"),
        pytest.param("snake_case", "snake-case", id="underscore-is-not-a-letter"),
        # Every run of non-letters becomes one separator, apostrophes included.
        pytest.param("Don't stop", "don-t-stop", id="apostrophe"),
        pytest.param("a  -  b", "a-b", id="run-collapsed"),
        pytest.param("a!!!b???c", "a-b-c", id="punctuation-runs"),
        pytest.param("--a--", "a", id="ends-stripped"),
        pytest.param("  padded  ", "padded", id="surrounding-whitespace"),
        pytest.param("line\nbreak\ttab", "line-break-tab", id="other-whitespace"),
        pytest.param("already-a-slug", "already-a-slug", id="unchanged"),
    ],
)
def test_slugify(text: str, expected: str) -> None:
    assert slugify(text) == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        # NFKD compatibility decomposition maps these to plain ASCII.
        pytest.param("\ufb01le", "file", id="ligature-fi"),
        pytest.param("\uff28\uff45\uff4c\uff4c\uff4f", "hello", id="fullwidth"),
        pytest.param("x\u00b2", "x2", id="superscript-two"),
        pytest.param("\u2460 first", "1-first", id="circled-digit"),
        pytest.param("e\u0301", "e", id="combining-accent"),
        pytest.param("\u01c5", "dz", id="digraph"),
    ],
)
def test_slugify_folds_compatibility_characters(text: str, expected: str) -> None:
    assert slugify(text) == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        # Characters with no ASCII decomposition are removed, not
        # transliterated: slugify is not a transliteration library. For
        # "Strasse" or "privet-mir", use a unidecode-based slugify instead.
        pytest.param("日本語", "", id="all-cjk-is-empty"),  # DESIGN.md: document this
        pytest.param("Привет мир", "", id="all-cyrillic-is-empty"),
        pytest.param("Ελληνικά", "", id="all-greek-is-empty"),
        pytest.param("Tokyo 東京 2026", "tokyo-2026", id="cjk-between-words"),
        # Removed, not replaced by a separator, so the word stays together...
        pytest.param("Straße", "strae", id="eszett-removed"),
        pytest.param("Søren", "sren", id="o-slash-removed"),
        # ...which also joins words that only non-ASCII text separated.
        pytest.param("Tokyo東京2026", "tokyo2026", id="cjk-joins-neighbours"),
    ],
)
def test_slugify_removes_characters_with_no_ascii_form(
    text: str, expected: str
) -> None:
    assert slugify(text) == expected


@pytest.mark.parametrize("text", ["", "   ", "!!!", "---", "\u00a0\u2003"])
def test_slugify_without_letters_or_digits_is_empty(text: str) -> None:
    assert slugify(text) == ""


SLUG_SAMPLES = [
    "Hello World",
    "Crème Brûlée",
    "Don't stop -- believing!",
    "Tokyo 東京 2026",
    "  __Mixed__ CASE 123  ",
    "\ufb01le \uff28\uff45\uff4c\uff4c\uff4f",
    "",
]


@pytest.mark.parametrize("text", SLUG_SAMPLES)
def test_slugify_output_alphabet(text: str) -> None:
    # Lowercase ASCII letters and digits in runs, joined by single separators.
    assert re.fullmatch(r"([a-z0-9]+(-[a-z0-9]+)*)?", slugify(text))


@pytest.mark.parametrize("text", SLUG_SAMPLES)
def test_slugify_is_idempotent(text: str) -> None:
    once = slugify(text)
    assert slugify(once) == once


# --- slugify: separator ---------------------------------------------------------------


@pytest.mark.parametrize(
    ("separator", "expected"),
    [
        pytest.param("_", "creme_brulee", id="underscore"),
        pytest.param(".", "creme.brulee", id="dot"),
        pytest.param("--", "creme--brulee", id="multi-character"),
        pytest.param("", "cremebrulee", id="empty-joins-words"),
    ],
)
def test_slugify_separator(separator: str, expected: str) -> None:
    assert slugify("Crème Brûlée", separator=separator) == expected


def test_slugify_separator_runs_in_input_collapse() -> None:
    assert slugify("a__b", separator="_") == "a_b"
    assert slugify("__a__", separator="_") == "a"


@pytest.mark.parametrize(
    "separator",
    [
        # A separator with letters or digits could not be told apart from the
        # slug's words, and stripping it from the ends would eat real letters.
        pytest.param("x", id="letter"),
        pytest.param("1", id="digit"),
        pytest.param("-x-", id="contains-letter"),
        pytest.param("é", id="non-ascii-letter"),
    ],
)
def test_slugify_rejects_alphanumeric_separator(separator: str) -> None:
    with pytest.raises(ValueError, match="separator"):
        slugify("a b", separator=separator)


# --- slugify: max_length --------------------------------------------------------------


@pytest.mark.parametrize(
    ("max_length", "expected"),
    [
        pytest.param(None, "creme-brulee", id="none-means-no-limit"),
        pytest.param(100, "creme-brulee", id="longer-than-slug"),
        pytest.param(12, "creme-brulee", id="exact-length"),
        pytest.param(11, "creme-brule", id="cuts-inside-a-word"),
        pytest.param(7, "creme-b", id="one-letter-of-next-word"),
        # Cutting right after the separator must not leave it trailing.
        pytest.param(6, "creme", id="no-trailing-separator"),
        pytest.param(5, "creme", id="cut-at-word-end"),
        pytest.param(1, "c", id="one"),
    ],
)
def test_slugify_max_length(max_length: int | None, expected: str) -> None:
    assert slugify("Crème Brûlée", max_length=max_length) == expected


def test_slugify_max_length_with_multi_character_separator() -> None:
    # "a--b" cut to 3 is "a--", and cut to 2 is "a-": strip a trailing
    # separator even when the cut left only part of it.
    assert slugify("a b", separator="--", max_length=3) == "a"
    assert slugify("a b", separator="--", max_length=2) == "a"


@pytest.mark.parametrize("text", SLUG_SAMPLES)
@pytest.mark.parametrize("max_length", [1, 2, 3, 5, 8])
def test_slugify_max_length_bounds_the_result(text: str, max_length: int) -> None:
    result = slugify(text, max_length=max_length)
    assert len(result) <= max_length
    assert not result.endswith("-")
    assert slugify(text).startswith(result)


@pytest.mark.parametrize("max_length", [0, -1])
def test_slugify_rejects_non_positive_max_length(max_length: int) -> None:
    with pytest.raises(ValueError, match="max_length"):
        slugify("a b", max_length=max_length)


# --- slugify: API misuse --------------------------------------------------------------


@pytest.mark.parametrize(
    "text",
    [
        pytest.param(None, id="none"),
        pytest.param(b"hello", id="bytes"),
        pytest.param(42, id="int"),
    ],
)
def test_slugify_rejects_non_str(text: object) -> None:
    with pytest.raises(TypeError):
        slugify(text)  # type: ignore[arg-type]


# --- truncate: text that fits is unchanged --------------------------------------------


@pytest.mark.parametrize(
    ("text", "max_length"),
    [
        pytest.param("", 1, id="empty"),
        pytest.param("hello", 10, id="shorter"),
        pytest.param("hello", 5, id="exactly-max-length"),
        pytest.param("a   b\n", 6, id="whitespace-untouched"),
    ],
)
def test_truncate_returns_text_that_fits_unchanged(text: str, max_length: int) -> None:
    assert truncate(text, max_length) == text


# --- truncate: cutting ----------------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "max_length", "expected"),
    [
        pytest.param("hello", 4, "hel…", id="one-over"),
        pytest.param("hello world", 8, "hello w…", id="cuts-inside-a-word"),
        # Whitespace is kept as is: no stripping before the suffix and no
        # collapsing of runs (both differ from textwrap.shorten).
        pytest.param("hello world", 7, "hello …", id="keeps-trailing-space"),
        pytest.param("a   b   c", 6, "a   b…", id="keeps-whitespace-runs"),
        pytest.param("line1\nline2", 8, "line1\nl…", id="keeps-newline"),
        pytest.param("hello", 1, "…", id="only-the-suffix-fits"),
    ],
)
def test_truncate(text: str, max_length: int, expected: str) -> None:
    assert truncate(text, max_length) == expected


@pytest.mark.parametrize(
    ("suffix", "max_length", "expected"),
    [
        pytest.param("...", 8, "hello...", id="three-dots"),
        pytest.param("", 5, "hello", id="empty-suffix"),
        pytest.param(" [more]", 12, "hello [more]", id="long-suffix"),
        pytest.param("...", 3, "...", id="max-length-equals-suffix"),
    ],
)
def test_truncate_suffix(suffix: str, max_length: int, expected: str) -> None:
    assert truncate("hello world, again", max_length, suffix=suffix) == expected


def test_truncate_empty_suffix_allows_zero_length() -> None:
    assert truncate("hello", 0, suffix="") == ""


def test_truncate_counts_code_points_like_len() -> None:
    # Length is len(): code points, not user-perceived characters. "e" plus a
    # combining accent is 2, so a cut can separate them.
    text = "cafe\u0301 au lait"
    result = truncate(text, 5)
    assert len(result) == 5
    assert result == "cafe…"


TRUNCATE_SAMPLES = [
    "",
    "a",
    "hello world",
    "a   b   c",
    "Crème Brûlée",
    "日本語のテキスト",
]


@pytest.mark.parametrize("text", TRUNCATE_SAMPLES)
@pytest.mark.parametrize("max_length", [1, 2, 3, 5, 8, 20])
@pytest.mark.parametrize("suffix", ["…", "...", ""])
def test_truncate_invariants(text: str, max_length: int, suffix: str) -> None:
    if max_length < len(suffix):
        return
    result = truncate(text, max_length, suffix=suffix)
    assert len(result) <= max_length
    if len(text) <= max_length:
        assert result == text
    else:
        assert len(result) == max_length
        assert result.endswith(suffix)
        assert text.startswith(result[: len(result) - len(suffix)])


# --- truncate: API misuse -------------------------------------------------------------


@pytest.mark.parametrize(
    ("max_length", "suffix"),
    [
        pytest.param(0, "…", id="zero-with-suffix"),
        pytest.param(2, "...", id="shorter-than-suffix"),
        pytest.param(-1, "", id="negative-with-empty-suffix"),
        pytest.param(-1, "…", id="negative"),
    ],
)
def test_truncate_rejects_max_length_shorter_than_suffix(
    max_length: int, suffix: str
) -> None:
    with pytest.raises(ValueError, match="max_length"):
        truncate("hello world", max_length, suffix=suffix)


def test_truncate_validates_arguments_even_when_text_fits() -> None:
    # Misuse is a bug in the caller whatever the data, so fail fast.
    with pytest.raises(ValueError, match="max_length"):
        truncate("", 0)


@pytest.mark.parametrize(
    "text",
    [
        pytest.param(None, id="none"),
        pytest.param(b"hello", id="bytes"),
        pytest.param(["hello"], id="list"),
    ],
)
def test_truncate_rejects_non_str(text: object) -> None:
    with pytest.raises(TypeError):
        truncate(text, 3)  # type: ignore[arg-type]
