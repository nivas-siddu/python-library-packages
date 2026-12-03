"""Guards the public API surface: everything exported must exist."""

import {{import_name}}
from {{import_name}} import {{error_class}}


def test_all_exports_exist() -> None:
    for name in {{import_name}}.__all__:
        assert hasattr({{import_name}}, name), f"{name} is in __all__ but missing"


def test_version_is_set() -> None:
    assert isinstance({{import_name}}.__version__, str)
    assert {{import_name}}.__version__


def test_base_error_is_exception() -> None:
    assert issubclass({{error_class}}, Exception)
