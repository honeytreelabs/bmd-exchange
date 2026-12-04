"""A parsed BMD journal: metadata plus all rows in file order."""

from dataclasses import dataclass
from decimal import Decimal

from bmd_exchange.model.columns import Column
from bmd_exchange.model.entry import JournalEntry


@dataclass(frozen=True, slots=True)
class Journal:
    """A parsed BMD journal export.

    :param entries: all journal rows in file order.
    :param encoding: character encoding the file was decoded with.
    :param delimiter: field delimiter used by the export.
    :param trailing_separator: whether the source terminates every line with
        an additional (empty) field - see ``BMD_CSV_handoff.md``, section 4a.
    :param source_name: file name of the source export, if read from disk.
    :param source_sha256: SHA-256 digest of the source file bytes for
        traceability, if read from disk.
    """

    entries: tuple[JournalEntry, ...]
    encoding: str = "cp1252"
    delimiter: str = ";"
    trailing_separator: bool = False
    source_name: str | None = None
    source_sha256: str | None = None

    @property
    def columns(self) -> tuple[Column, ...]:
        """Canonical column order of the export header."""
        return tuple(Column)

    def total_amount(self) -> Decimal:
        """Sum of all parsed ``Betrag`` values (blank amounts count as zero).

        The handoff document suggests this as the first reconciliation sanity
        check: debit/credit legs should largely cancel out.

        :returns: exact decimal sum over all entries.
        """
        return sum((entry.amount for entry in self.entries if entry.amount is not None), Decimal(0))
