"""Exception hierarchy for pyutils-kit.

Errors caused by the data a caller passes in subclass :class:`PyutilsKitError`,
so callers can handle every data error from this library with one ``except``.
Misusing the API (for example, passing an invalid argument value) raises the
built-in ``ValueError`` or ``TypeError`` instead, as the standard library does.
"""


class PyutilsKitError(Exception):
    """Base class for data errors raised by pyutils-kit."""


class ConversionError(PyutilsKitError, ValueError):
    """A value could not be converted to the requested type.

    Also a ``ValueError``, so code that already catches ``ValueError`` keeps
    working.
    """
