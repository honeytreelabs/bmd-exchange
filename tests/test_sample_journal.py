"""Integration tests against the real sample journal (skipped when absent).

The sample ``samples/Poisel 2026 Journal.csv`` contains real account data and
is gitignored; these tests only run in-house where the file is present.
"""

from decimal import Decimal
from pathlib import Path

import pytest

from bmd_exchange.csv_io import read_journal, write_journal
from bmd_exchange.model import Column, Journal, JournalEntry

pytestmark = pytest.mark.integration


def test_sample_journal_row_count(sample_journal_path: Path) -> None:
    journal = read_journal(sample_journal_path)

    assert len(journal.entries) == 724  # handoff §3a


def test_sample_journal_header_matches_canonical_order(sample_journal_path: Path) -> None:
    journal = read_journal(sample_journal_path)

    assert journal.trailing_separator is True  # handoff §4a
    assert journal.encoding == "cp1252"
    assert journal.delimiter == ";"


def test_sample_journal_all_dates_and_amounts_parsed(sample_journal_path: Path) -> None:
    journal = read_journal(sample_journal_path)

    assert all(entry.document_date is not None for entry in journal.entries)
    assert all(entry.amount is not None for entry in journal.entries)


def test_sample_journal_totals_reconcile(sample_journal_path: Path) -> None:
    """Sanity check per handoff §12: debit/credit legs should largely cancel."""
    journal = read_journal(sample_journal_path)

    total = journal.total_amount()
    debit = sum(
        (e.amount for e in journal.entries if e.raw_value(Column.POSTING_CODE) == "S" and e.amount is not None),
        Decimal(0),
    )
    credit = sum(
        (e.amount for e in journal.entries if e.raw_value(Column.POSTING_CODE) == "H" and e.amount is not None),
        Decimal(0),
    )

    assert total == debit + credit
    # The reference export is dominated by balanced S/H leg pairs; the net
    # should stay far below the sum of absolute leg amounts.
    absolute = sum((abs(e.amount) for e in journal.entries if e.amount is not None), Decimal(0))
    assert abs(total) < absolute


def test_sample_journal_document_numbers_are_strings(sample_journal_path: Path) -> None:
    journal = read_journal(sample_journal_path)

    numbers = {entry.raw_value(Column.DOCUMENT_NUMBER) for entry in journal.entries}
    assert len(numbers) == 24  # handoff §3a
    assert any("-" in number for number in numbers)  # alphanumeric external refs


def test_sample_journal_sha256_is_recorded(sample_journal_path: Path) -> None:
    journal = read_journal(sample_journal_path)

    assert journal.source_name == "Poisel 2026 Journal.csv"
    assert journal.source_sha256 is not None
    assert len(journal.source_sha256) == 64


def test_sample_journal_round_trip_preserves_all_entries(sample_journal_path: Path, tmp_path: Path) -> None:
    journal: Journal = read_journal(sample_journal_path)
    target = tmp_path / "roundtrip.csv"

    write_journal(journal, target)
    reread = read_journal(target)

    assert [entry.raw for entry in reread.entries] == [entry.raw for entry in journal.entries]
    assert [(entry.document_date, entry.amount) for entry in reread.entries] == [
        (entry.document_date, entry.amount) for entry in journal.entries
    ]
    assert reread.total_amount() == journal.total_amount()


def test_sample_journal_entries_are_immutable(sample_journal_path: Path) -> None:
    journal = read_journal(sample_journal_path)
    entry: JournalEntry = journal.entries[0]

    with pytest.raises(AttributeError):
        entry.amount = Decimal(0)  # ty: ignore[invalid-assignment]
