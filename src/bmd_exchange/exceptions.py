"""Exceptions for BMD journal parsing and serialisation."""


class JournalFormatError(ValueError):
    """Base class for all BMD journal format violations.

    The strict reader intentionally fails on schema changes or unexpected
    formats instead of silently coercing values (``BMD_CSV_handoff.md``, §4).
    """


class JournalHeaderError(JournalFormatError):
    """Raised when the journal header does not match the expected schema."""


class JournalRowError(JournalFormatError):
    """Raised when a data row violates the expected schema.

    :param ordinal: 1-based ordinal of the offending data row.
    :param message: description of the violation.
    """

    def __init__(self, ordinal: int, message: str) -> None:
        super().__init__(f"row {ordinal}: {message}")
        self.ordinal = ordinal
