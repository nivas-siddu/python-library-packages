"""Exception hierarchy for {{dist_name}}.

Every exception this library raises inherits from :class:`{{error_class}}`,
so callers can catch all library errors with a single ``except`` clause.
"""


class {{error_class}}(Exception):
    """Base class for all errors raised by {{dist_name}}."""
