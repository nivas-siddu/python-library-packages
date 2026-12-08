"""Hide secrets: mask one secret, or redact sensitive keys in nested data.

Secure by default: the safe behaviour needs no configuration, and revealing
more is an explicit choice. This module does not detect secrets in free
text; redact only hides values under the keys it is given.
"""

from collections.abc import Iterable, Mapping
from typing import Any, Final

DEFAULT_SENSITIVE_KEYS: Final[frozenset[str]] = frozenset(
    {
        "access_token",
        "api_key",
        "apikey",
        "authorization",
        "client_secret",
        "cookie",
        "credentials",
        "id_token",
        "passwd",
        "password",
        "private_key",
        "proxy_authorization",
        "refresh_token",
        "secret",
        "set_cookie",
        "token",
        "x_api_key",
    }
)
"""Key names that :func:`redact` hides by default, stored normalized.

Matching is exact after normalization, so names such as ``db_password`` are
not covered. Extend the set with ``DEFAULT_SENSITIVE_KEYS | {"db_password"}``.
"""


def mask_secret(
    value: str, *, visible: int = 4, min_length: int = 16, mask: str = "…"
) -> str:
    """Mask a secret, showing at most a few characters from its ends.

    Shows ``visible`` characters in total, split between the start and the
    end (an odd one goes to the start, where prefixes such as ``sk-`` say what
    kind of key it is), but never more than a quarter of the secret, and
    nothing at all if it is shorter than ``min_length``. The output has the
    same length for every secret long enough to show its ends, so it does not
    reveal the secret's length.

    Args:
        value: The secret to mask.
        visible: The most characters to show, in total.
        min_length: Shorter secrets are replaced by ``mask`` alone.
        mask: Replaces the hidden middle.

    Returns:
        The masked secret, such as ``"sk…YZ"``, or ``mask`` alone.

    Raises:
        TypeError: ``value`` is not a ``str``, including ``None``.
        ValueError: ``visible`` or ``min_length`` is negative.

    Examples:
        >>> mask_secret("sk-proj-1234567890abcdefXYZ")
        'sk…YZ'
        >>> mask_secret("hunter2")
        '…'
    """
    if not isinstance(value, str):
        raise TypeError(f"value must be a str, not {type(value).__name__}")
    if visible < 0:
        raise ValueError(f"visible must be non-negative, got {visible}")
    if min_length < 0:
        raise ValueError(f"min_length must be non-negative, got {min_length}")

    shown = min(visible, len(value) // 4) if len(value) >= min_length else 0
    if shown == 0:
        return mask
    head = (shown + 1) // 2
    tail = shown // 2
    # value[len(value) - tail:], not value[-tail:]: with tail == 0 the latter
    # is value[-0:], which is the whole secret.
    return value[:head] + mask + value[len(value) - tail :]


def redact(
    data: Any,
    *,
    keys: Iterable[str] = DEFAULT_SENSITIVE_KEYS,
    replacement: str = "[REDACTED]",
) -> Any:
    """Return a copy of ``data`` with the value of every sensitive key replaced.

    Mappings are searched at any depth, including inside lists and tuples. A
    key matches if it equals one of ``keys`` after both are lowercased and
    ``-`` is treated as ``_``: ``"Api-Key"`` matches ``"api_key"``, but
    ``"tokenizer"`` does not match ``"token"``. A matching key's whole value
    is replaced, whatever its type.

    The input is not modified: mappings become new dicts, and lists and
    tuples are rebuilt. Other values are returned as they are; to redact a
    dataclass or other object, use ``redact(to_jsonable(obj))``.

    Args:
        data: The structure to redact.
        keys: The key names to hide. Replaces the defaults; to extend them,
            pass ``DEFAULT_SENSITIVE_KEYS | {"db_password"}``.
        replacement: Replaces each sensitive value.

    Returns:
        The redacted copy.

    Raises:
        TypeError: ``keys`` is a single ``str`` rather than a collection of
            names, or contains something other than a ``str``.

    Examples:
        >>> redact({"user": "ana", "Password": "hunter2"})
        {'user': 'ana', 'Password': '[REDACTED]'}
    """
    # A str is an iterable of characters: keys="password" would hide keys
    # named "p", "a", "s", ... and nothing useful.
    if isinstance(keys, str):
        raise TypeError(
            f"keys must be a collection of key names, not a single str; "
            f"use keys={{{keys!r}}}"
        )
    normalized: set[str] = set()
    for key in keys:
        if not isinstance(key, str):
            raise TypeError(
                f"keys must contain only str, not {type(key).__name__}: {key!r}"
            )
        normalized.add(_normalize(key))
    return _redact(data, frozenset(normalized), replacement)


def _normalize(key: str) -> str:
    """Return ``key`` in the form used for matching."""
    return key.lower().replace("-", "_")


def _redact(data: Any, keys: frozenset[str], replacement: str) -> Any:
    """Redact ``data`` recursively, given already-normalized ``keys``."""
    if isinstance(data, Mapping):
        return {
            key: (
                replacement
                if isinstance(key, str) and _normalize(key) in keys
                else _redact(value, keys, replacement)
            )
            for key, value in data.items()
        }
    # Plain list and tuple, not type(data)(...): a namedtuple's constructor
    # does not take an iterable.
    if isinstance(data, list):
        return [_redact(item, keys, replacement) for item in data]
    if isinstance(data, tuple):
        return tuple(_redact(item, keys, replacement) for item in data)
    return data
