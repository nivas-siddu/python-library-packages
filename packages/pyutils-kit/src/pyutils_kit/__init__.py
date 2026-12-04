"""Dependency-free helpers for config values, formatting, nested data and JSON."""

from importlib.metadata import version as _version

from pyutils_kit._conversion import to_bool, to_int
from pyutils_kit._dates import format_duration, parse_datetime
from pyutils_kit._mappings import deep_merge, get_in
from pyutils_kit._redaction import DEFAULT_SENSITIVE_KEYS, mask_secret, redact
from pyutils_kit._serialization import JSONValue, to_jsonable
from pyutils_kit._sizes import format_bytes, parse_bytes
from pyutils_kit._text import slugify, truncate
from pyutils_kit.exceptions import ConversionError, PyutilsKitError

__version__ = _version("pyutils-kit")

__all__ = [
    "DEFAULT_SENSITIVE_KEYS",
    "ConversionError",
    "JSONValue",
    "PyutilsKitError",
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
