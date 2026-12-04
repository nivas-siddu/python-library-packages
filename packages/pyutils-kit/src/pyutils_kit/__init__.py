"""Small, dependency-free utilities for strings, files, dates and collections."""

from importlib.metadata import version as _version

from pyutils_kit._conversion import to_bool, to_int
from pyutils_kit.exceptions import ConversionError, PyutilsKitError

__version__ = _version("pyutils-kit")

__all__ = [
    "ConversionError",
    "PyutilsKitError",
    "__version__",
    "to_bool",
    "to_int",
]
