"""Dependency-free helpers for config values, formatting, nested data and JSON."""

from importlib.metadata import version as _version

from py_kit_box._conversion import to_bool, to_int
from py_kit_box._dates import format_duration, parse_datetime
from py_kit_box._mappings import deep_merge, get_in
from py_kit_box._redaction import DEFAULT_SENSITIVE_KEYS, mask_secret, redact
from py_kit_box._serialization import JSONValue, to_jsonable
from py_kit_box._sizes import format_bytes, parse_bytes
from py_kit_box._text import slugify, truncate
from py_kit_box.exceptions import ConversionError, PyKitBoxError

__version__ = _version("py-kit-box")

__all__ = [
    "DEFAULT_SENSITIVE_KEYS",
    "ConversionError",
    "JSONValue",
    "PyKitBoxError",
    "__version__",
    "deep_merge",
    "format_bytes",
    "format_duration",
    "get_in",
    "mask_secret",
    "parse_bytes",
    "parse_datetime",
    "redact",
    "slugify",
    "to_bool",
    "to_int",
    "to_jsonable",
    "truncate",
]
