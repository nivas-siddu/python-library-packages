"""{{description}}"""

from importlib.metadata import version as _version

from {{import_name}}.exceptions import {{error_class}}

__version__ = _version("{{dist_name}}")

__all__ = [
    "{{error_class}}",
    "__version__",
]
