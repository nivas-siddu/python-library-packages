"""Small, dependency-free utilities for strings, files, dates and collections."""

from importlib.metadata import version as _version

from pyutils_kit.exceptions import PyutilsKitError

__version__ = _version("pyutils-kit")

__all__ = [
    "PyutilsKitError",
    "__version__",
]
