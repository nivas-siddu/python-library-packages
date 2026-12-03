"""Exception hierarchy for {{dist_name}}.

Errors caused by the data a caller passes in subclass :class:`{{error_class}}`,
so callers can handle every data error from this library with one ``except``.
Misusing the API (for example, passing an invalid argument value) raises the
built-in ``ValueError`` or ``TypeError`` instead, as the standard library does.
"""


class {{error_class}}(Exception):
    """Base class for data errors raised by {{dist_name}}."""
