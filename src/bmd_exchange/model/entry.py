"""Typed representation of a single journal row (ledger leg)."""

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Any

from bmd_exchange.model.columns import Column
from bmd_exchange.model.frozen_mapping import FrozenMapping
from bmd_exchange.parsing import parse_amount


@dataclass(frozen=True, slots=True)
class JournalEntry:
    """One journal row, i.e. one ledger leg of a posting.

    Every original field value is kept verbatim in :attr:`raw` alongside the
    strictly parsed values the reader derived from them, guaranteeing lossless
    round-trips and traceability. Rows are individual ledger legs; grouping
    them into economic transactions is out of scope for now (see
    ``BMD_CSV_handoff.md``, section 6).

    :param record_ordinal: 1-based ordinal of the row within the journal.
    :param raw: original field values keyed by column name. Stored as an
        immutable snapshot (a :class:`~bmd_exchange.model.FrozenMapping`), so
        raw and parsed values cannot diverge. Deep copies keep the immutable
        type; use :meth:`as_serializable` for plain-dictionary output.
    :param document_date: parsed ``Beleg-Dat``, ``None`` if blank.
    :param amount: parsed ``Betrag``, ``None`` if blank.
    """

    record_ordinal: int
    raw: Mapping[str, str]
    document_date: date | None = None
    amount: Decimal | None = None

    def __post_init__(self) -> None:
        # The dataclass is frozen, but a plain mapping argument would still be
        # mutable from outside; keep an immutable copy so that the raw values
        # the writer re-emits always match the values parsed at read time.
        object.__setattr__(self, "raw", FrozenMapping(self.raw))

    def as_serializable(self) -> dict[str, Any]:
        """Return a plain-dictionary snapshot for serialisation.

        This is the supported conversion for data exchange: unlike
        ``dataclasses.asdict`` (which preserves the immutable mapping type for
        ``raw``), the ``raw`` field here is a plain dictionary, matching the
        initial release's ``asdict`` shape. ``Decimal`` and ``date`` typed
        fields are passed through unchanged; entries with blank typed fields
        are fully JSON-serialisable.

        :returns: plain dictionary with all fields of this entry.
        """
        return {
            "record_ordinal": self.record_ordinal,
            "raw": dict(self.raw),
            "document_date": self.document_date,
            "amount": self.amount,
        }

    def raw_value(self, column: Column) -> str:
        """Return the original field value for *column* verbatim.

        :param column: journal column to look up.
        :returns: the raw field value (may be blank).
        """
        return self.raw[column.value]

    @property
    def tax_percent(self) -> Decimal | None:
        """Parsed ``Proz``; ``None`` if blank (blank and ``0`` stay distinct).

        :raises ValueError: if the raw value is non-blank but malformed.
        """
        return parse_amount(self.raw_value(Column.TAX_PERCENT))

    @property
    def tax_amount(self) -> Decimal | None:
        """Parsed ``Steuer``; ``None`` if blank.

        :raises ValueError: if the raw value is non-blank but malformed.
        """
        return parse_amount(self.raw_value(Column.TAX_AMOUNT))

    @property
    def discount(self) -> Decimal | None:
        """Parsed ``Skonto``; ``None`` if blank.

        :raises ValueError: if the raw value is non-blank but malformed.
        """
        return parse_amount(self.raw_value(Column.DISCOUNT))
