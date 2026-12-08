"""Turn text into URL slugs, and shorten text to a length limit."""

import re
import unicodedata
from typing import Final

# Matched after folding to lowercase ASCII, so this is every run of characters
# that are not letters or digits.
_NON_ALPHANUMERIC_RUN: Final = re.compile(r"[^a-z0-9]+")


def slugify(text: str, *, separator: str = "-", max_length: int | None = None) -> str:
    """Convert text to a lowercase ASCII slug, such as for a URL.

    Accented and compatibility characters are folded to ASCII (Unicode NFKD):
    ``"Crème"`` becomes ``"creme"`` and the ligature ``"ﬁ"`` becomes
    ``"fi"``. Each run of characters that are not letters or digits becomes
    one ``separator``, and separators are stripped from the ends.

    Characters with no ASCII decomposition, such as CJK, Cyrillic, ``ß`` and
    ``ø``, are removed: ``"Straße"`` gives ``"strae"``, and text written
    entirely in such a script gives ``""``. This function does not
    transliterate; use a ``unidecode``-based slugify for that.

    Args:
        text: The text to convert.
        separator: Joins the words of the slug. May be empty or several
            characters long, but must not contain letters or digits.
        max_length: If given, the slug is cut to at most this many
            characters, and any separator the cut leaves at the end, even a
            partial one, is removed.

    Returns:
        The slug. Empty if ``text`` has no letters or digits with an ASCII
        form.

    Raises:
        TypeError: ``text`` is not a ``str``.
        ValueError: ``separator`` contains a letter or digit, or
            ``max_length`` is less than 1.

    Examples:
        >>> slugify("Crème Brûlée")
        'creme-brulee'
        >>> slugify("Crème Brûlée", separator="_", max_length=6)
        'creme'
    """
    if not isinstance(text, str):
        raise TypeError(f"text must be a str, not {type(text).__name__}")
    # A separator with letters or digits could not be told apart from the
    # words, and strip() would eat real letters from the ends.
    if any(char.isalnum() for char in separator):
        raise ValueError(
            f"separator must not contain letters or digits, got {separator!r}"
        )
    if max_length is not None and max_length < 1:
        raise ValueError(f"max_length must be at least 1, got {max_length}")

    folded = unicodedata.normalize("NFKD", text)
    ascii_text = folded.encode("ascii", "ignore").decode("ascii").lower()
    # strip()/rstrip() take a set of characters, which also removes a partial
    # separator. Slug words are [a-z0-9] only, so no letters are lost.
    slug = _NON_ALPHANUMERIC_RUN.sub(separator, ascii_text).strip(separator)
    if max_length is not None:
        slug = slug[:max_length].rstrip(separator)
    return slug


def truncate(text: str, max_length: int, *, suffix: str = "…") -> str:
    """Shorten text to at most ``max_length`` characters, suffix included.

    Text that fits is returned unchanged. Longer text is cut at a character,
    not at a word, and ``suffix`` is appended. Unlike ``textwrap.shorten``,
    whitespace is kept exactly as it is. Length is ``len()``, which counts
    code points, so a cut can separate a letter from a combining accent.

    Args:
        text: The text to shorten.
        max_length: The longest result allowed, including ``suffix``.
        suffix: Appended to text that was cut.

    Returns:
        ``text`` if it fits, otherwise its start followed by ``suffix``.

    Raises:
        TypeError: ``text`` is not a ``str``.
        ValueError: ``max_length`` is shorter than ``suffix`` (this includes
            any negative value). Checked even when ``text`` fits.

    Examples:
        >>> truncate("hello world", 8)
        'hello w…'
        >>> truncate("hello world", 8, suffix="...")
        'hello...'
    """
    if not isinstance(text, str):
        raise TypeError(f"text must be a str, not {type(text).__name__}")
    # len(suffix) >= 0, so this also rejects every negative max_length.
    if max_length < len(suffix):
        raise ValueError(
            f"max_length must be at least len(suffix) = {len(suffix)}, got {max_length}"
        )
    if len(text) <= max_length:
        return text
    return text[: max_length - len(suffix)] + suffix
