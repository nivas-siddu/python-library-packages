"""Read from and merge nested dicts and lists, such as parsed JSON or config."""

from collections.abc import Mapping, Sequence
from typing import Any, Final

# Sequences that get_in never indexes into: "text.0" is a missing path, not "t".
_TEXT_TYPES: Final = (str, bytes, bytearray)

# Returned by _step when a segment is not found. A private object, not None,
# because None is a value that a key can legitimately hold.
_NOT_FOUND: Final = object()


def get_in(
    data: Mapping[str, Any] | Sequence[Any],
    path: str | Sequence[str | int],
    default: Any = None,
    *,
    sep: str = ".",
) -> Any:
    """Return the value at ``path`` in nested mappings and sequences.

    ``path`` is either a string such as ``"a.items.0.id"``, split on ``sep``,
    or a sequence of keys and indices such as ``["a.b", "items", 0]``, which
    can name keys that contain ``sep``. A segment indexes a sequence only if
    it is a non-negative int or a string of ASCII digits; negative indices are
    not supported. Strings and bytes are never indexed into.

    Missing data is not an error: a missing key, an index out of range, or a
    path that runs into a scalar returns ``default``. A key that holds
    ``None`` returns ``None``. Lookups never insert keys, even into a
    ``defaultdict``.

    Args:
        data: The structure to read from.
        path: Where to read, as a ``sep``-separated string or a sequence of
            keys and indices.
        default: Returned when ``path`` does not exist in ``data``.
        sep: Separator for a string ``path``.

    Returns:
        The value at ``path`` (not a copy), or ``default``.

    Raises:
        ValueError: ``path`` is empty, a string ``path`` has an empty segment
            (as in ``"a..b"``), or ``sep`` is empty.
        TypeError: ``path`` is not a string or sequence, or one of its
            segments is not a ``str`` or ``int`` (``bool`` is rejected).

    Examples:
        >>> config = {"db": {"replicas": [{"host": "r1"}, {"host": "r2"}]}}
        >>> get_in(config, "db.replicas.1.host")
        'r2'
        >>> get_in(config, "db.replicas.5.host", default="none")
        'none'
        >>> get_in({"a.b": 1}, ["a.b"])
        1
    """
    current: object = data
    for segment in _split_path(path, sep):
        current = _step(current, segment)
        if current is _NOT_FOUND:
            return default
    return current


def deep_merge(base: Mapping[str, Any], override: Mapping[str, Any]) -> dict[str, Any]:
    """Return a new dict of ``base`` with ``override`` merged in, recursively.

    Where both sides hold a mapping under the same key, the two are merged.
    Otherwise the value from ``override`` wins: lists are replaced rather
    than concatenated, and ``None`` replaces the old value rather than
    deleting the key. Keys keep ``base``'s order, followed by new keys from
    ``override``.

    Neither input is modified. Every mapping in the result is a new plain
    ``dict``, so changing the result never changes an input. Other values,
    lists included, are shared with the inputs, not copied.

    Args:
        base: The starting values.
        override: The values that take precedence.

    Returns:
        The merged dict.

    Raises:
        TypeError: ``base`` or ``override`` is not a mapping.

    Examples:
        >>> base = {"db": {"host": "localhost", "port": 5432}, "debug": False}
        >>> deep_merge(base, {"db": {"host": "prod"}, "debug": True})
        {'db': {'host': 'prod', 'port': 5432}, 'debug': True}
    """
    if not isinstance(base, Mapping):
        raise TypeError(f"base must be a mapping, not {type(base).__name__}")
    if not isinstance(override, Mapping):
        raise TypeError(f"override must be a mapping, not {type(override).__name__}")
    merged = _copy_mapping(base)
    _merge_into(merged, override)
    return merged


def _split_path(path: str | Sequence[str | int], sep: str) -> Sequence[str | int]:
    """Validate ``path`` and return its segments."""
    if not sep:
        raise ValueError("sep must not be empty")
    if isinstance(path, str):
        if not path:
            raise ValueError("path must not be empty")
        segments = path.split(sep)
        if "" in segments:
            raise ValueError(
                f"path {path!r} has an empty segment; to look up the key '', "
                "pass the path as a sequence"
            )
        return segments
    if isinstance(path, bytes | bytearray) or not isinstance(path, Sequence):
        raise TypeError(
            f"path must be a str or a sequence of str and int, "
            f"not {type(path).__name__}"
        )
    if not path:
        raise ValueError("path must not be empty")
    for segment in path:
        # bool first: it is a subclass of int, and True would mean index 1.
        if isinstance(segment, bool) or not isinstance(segment, str | int):
            raise TypeError(
                f"path segments must be str or int, not {type(segment).__name__}: "
                f"{segment!r} in {path!r}"
            )
    return path


def _step(container: object, segment: str | int) -> object:
    """Return ``container[segment]``, or _NOT_FOUND if it does not exist."""
    if isinstance(container, Mapping):
        # .get, not []: container[segment] would insert the key into a
        # defaultdict.
        return container.get(segment, _NOT_FOUND)
    if isinstance(container, Sequence) and not isinstance(container, _TEXT_TYPES):
        index = _as_index(segment)
        if index is not None and index < len(container):
            return container[index]
    return _NOT_FOUND


def _as_index(segment: str | int) -> int | None:
    """Return ``segment`` as a non-negative sequence index, or None."""
    if isinstance(segment, int):
        return segment if segment >= 0 else None
    # isascii() too: isdigit() alone accepts Arabic-Indic digits and "\u00b2".
    if segment.isascii() and segment.isdigit():
        return int(segment)
    return None


def _merge_into(target: dict[Any, Any], override: Mapping[Any, Any]) -> None:
    """Merge ``override`` into ``target``, a dict this module created."""
    for key, value in override.items():
        current = target.get(key)
        # `current` can only be a dict that _copy_mapping made, never an
        # input's dict, so updating it in place is safe.
        if isinstance(current, dict) and isinstance(value, Mapping):
            _merge_into(current, value)
        else:
            target[key] = _copy_value(value)


def _copy_mapping(mapping: Mapping[Any, Any]) -> dict[Any, Any]:
    """Copy ``mapping`` and every mapping nested in it into new plain dicts."""
    return {key: _copy_value(value) for key, value in mapping.items()}


def _copy_value(value: object) -> object:
    """Copy ``value`` if it is a mapping; return anything else unchanged."""
    return _copy_mapping(value) if isinstance(value, Mapping) else value
