"""Small, dependency-free utilities for strings, files, dates and collections."""

from importlib.metadata import version as _version

from pyutils_kit._conversion import to_bool, to_int
from pyutils_kit._mappings import deep_merge, get_in
from pyutils_kit._sizes import format_bytes, parse_bytes
from pyutils_kit._text import slugify, truncate
from pyutils_kit.exceptions import ConversionError, PyutilsKitError

__version__ = _version("pyutils-kit")

__all__ = [
    "ConversionError",
    "PyutilsKitError",
    "__version__",
    "deep_merge",
    "format_bytes",
    "get_in",
    "parse_bytes",
    "slugify",
    "to_bool",
    "to_int",
    "truncate",
]
