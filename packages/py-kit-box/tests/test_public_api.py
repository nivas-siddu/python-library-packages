"""Guards the public API surface: everything exported must exist."""

import py_kit_box
from py_kit_box import PyKitBoxError


def test_all_exports_exist() -> None:
    for name in py_kit_box.__all__:
        assert hasattr(py_kit_box, name), f"{name} is in __all__ but missing"


def test_version_is_set() -> None:
    assert isinstance(py_kit_box.__version__, str)
    assert py_kit_box.__version__


def test_base_error_is_exception() -> None:
    assert issubclass(PyKitBoxError, Exception)
