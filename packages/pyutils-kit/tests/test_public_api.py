"""Guards the public API surface: everything exported must exist."""

import pyutils_kit
from pyutils_kit import PyutilsKitError


def test_all_exports_exist() -> None:
    for name in pyutils_kit.__all__:
        assert hasattr(pyutils_kit, name), f"{name} is in __all__ but missing"


def test_version_is_set() -> None:
    assert isinstance(pyutils_kit.__version__, str)
    assert pyutils_kit.__version__


def test_base_error_is_exception() -> None:
    assert issubclass(PyutilsKitError, Exception)
