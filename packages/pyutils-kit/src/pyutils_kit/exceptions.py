"""Exception hierarchy for pyutils-kit.

Every exception this library raises inherits from :class:`PyutilsKitError`,
so callers can catch all library errors with a single ``except`` clause.
"""


class PyutilsKitError(Exception):
    """Base class for all errors raised by pyutils-kit."""
