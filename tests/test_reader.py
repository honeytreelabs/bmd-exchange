"""Unit tests for the strict journal reader."""

import hashlib
from decimal import Decimal
from pathlib import Path

import pytest

from bmd_exchange.csv_io import read_journal
from bmd_exchange.exceptions import JournalFormatError, JournalHeaderError, JournalRowError
from bmd_exchange.model import Column
from tests.helpers import column, make_csv, make_row, write_csv

ROW_BANK_CHARGE = make_row(
    {
        Column.SEQUENCE_NUMBER.value: "3",
        Column.DOCUMENT_DATE.value: "15.01.2026",
        Column.BOOKING_SYMBOL.value: "BK",
        Column.DOCUMENT_NUMBER.value: "00042",
        Column.ACCOUNT.value: "7790",
        Column.COUNTER_ACCOUNT.value: "2800",
        Column.POSTING_CODE.value: "S",
        Column.CURRENCY.value: "EUR",
        Column.AMOUNT.value: "23,20",
        Column.PERIOD.value: "1",
    }
)


@pytest.mark.unit
def test_read_journal_parses_synthetic_rows(tmp_path: Path) -> None:
    path = tmp_path / "journal.csv"
    write_csv(str(path), make_csv([ROW_BANK_CHARGE]))

    journal = read_journal(path)

    assert len(journal.entries) == 1
    entry = journal.entries[0]
    assert entry.record_ordinal == 1
    assert entry.document_date is not None
    assert entry.document_date.isoformat() == "2026-01-15"
    assert entry.amount == Decimal("23.20")
    assert entry.raw_value(Column.BOOKING_SYMBOL) == "BK"
    assert entry.raw_value(Column.DOCUMENT_NUMBER) == "00042"  # leading zeros preserved
    assert journal.trailing_separator is True
    assert journal.delimiter == ";"
    assert journal.source_name == "journal.csv"
    assert journal.source_sha256 is not None


@pytest.mark.unit
def test_read_journal_accepts_missing_trailing_separator(tmp_path: Path) -> None:
    path = tmp_path / "journal.csv"
    write_csv(str(path), make_csv([ROW_BANK_CHARGE], trailing_separator=False))

    journal = read_journal(path)

    assert journal.trailing_separator is False
    assert len(journal.entries) == 1


@pytest.mark.unit
def test_read_journal_detects_windows_1252_encoding(tmp_path: Path) -> None:
    path = tmp_path / "journal.csv"
    row = make_row({Column.TEXT.value: "Foerderung \u00d6sterreich"})
    write_csv(str(path), make_csv([row]))
    path.write_bytes(path.read_text(encoding="utf-8").encode("cp1252"))

    journal = read_journal(path)

    assert journal.encoding == "cp1252"
    assert journal.entries[0].raw_value(Column.TEXT) == "Foerderung \u00d6sterreich"


@pytest.mark.unit
def test_read_journal_detects_utf8_bom(tmp_path: Path) -> None:
    path = tmp_path / "journal.csv"
    row = make_row({Column.TEXT.value: "F\u00f6rderung"})
    path.write_bytes(make_csv([row]).encode("utf-8-sig"))

    journal = read_journal(path)

    assert journal.encoding == "utf-8-sig"
    assert journal.entries[0].raw_value(Column.TEXT) == "F\u00f6rderung"


@pytest.mark.unit
def test_read_journal_rejects_undecodable_bytes(tmp_path: Path) -> None:
    path = tmp_path / "journal.csv"
    # 0x81 and 0x8D are undefined in Windows-1252 and invalid in UTF-8.
    path.write_bytes(b"\x81garbage\x8d")

    with pytest.raises(JournalFormatError, match="cannot decode"):
        read_journal(path)


@pytest.mark.unit
def test_read_journal_detects_bomless_utf8_as_utf8(tmp_path: Path) -> None:
    """A BOM-less UTF-8 source must be recorded as utf-8, not utf-8-sig."""
    path = tmp_path / "journal.csv"
    row = make_row({Column.TEXT.value: "F\u00f6rderung"})
    path.write_bytes(make_csv([row]).encode("utf-8"))

    journal = read_journal(path)

    assert journal.encoding == "utf-8"
    assert journal.entries[0].raw_value(Column.TEXT) == "F\u00f6rderung"


@pytest.mark.unit
def test_read_journal_wraps_malformed_csv_in_journal_row_error(tmp_path: Path) -> None:
    """An unterminated quoted field must not leak a raw csv.Error."""
    path = tmp_path / "journal.csv"
    header = ";".join(column.value for column in Column) + ";"
    # Quote opened in Text and never closed.
    path.write_text(header + "\n" + "" + ";" * 14 + '"unterminated\n', encoding="utf-8")

    with pytest.raises(JournalRowError, match="malformed CSV") as exc_info:
        read_journal(path)
    assert exc_info.value.ordinal == 1


@pytest.mark.unit
def test_read_journal_treats_utf8_sig_alias_as_utf8_without_bom(tmp_path: Path) -> None:
    """Codec aliases (e.g. ``UTF_8_SIG``) must not tag a BOM-less source."""
    path = tmp_path / "journal.csv"
    row = make_row({Column.TEXT.value: "Foerderung \u00d6sterreich"})
    path.write_bytes(make_csv([row]).encode("utf-8"))

    journal = read_journal(path, encoding_candidates=("UTF_8_SIG", "cp1252"))

    assert journal.encoding == "utf-8"
    assert journal.entries[0].raw_value(Column.TEXT) == "Foerderung \u00d6sterreich"


@pytest.mark.unit
def test_read_journal_accepts_utf8_alias_candidates(tmp_path: Path) -> None:
    path = tmp_path / "journal.csv"
    row = make_row({Column.AMOUNT.value: "1,00"})
    path.write_bytes(make_csv([row]).encode("utf-8"))

    journal = read_journal(path, encoding_candidates=("utf_8",))

    assert journal.encoding == "utf-8"


@pytest.mark.unit
def test_read_journal_rejects_wrong_header(tmp_path: Path) -> None:
    path = tmp_path / "journal.csv"
    text = make_csv([ROW_BANK_CHARGE]).replace("Betrag", "Amount", 1)
    write_csv(str(path), text)

    with pytest.raises(JournalHeaderError, match="unexpected header"):
        read_journal(path)


@pytest.mark.unit
def test_read_journal_rejects_empty_file(tmp_path: Path) -> None:
    path = tmp_path / "journal.csv"
    write_csv(str(path), "")

    with pytest.raises(JournalHeaderError, match="empty"):
        read_journal(path)


@pytest.mark.unit
@pytest.mark.parametrize(
    "values",
    [
        ["a", "b"],  # too narrow
        [""] * 22,  # one field missing
        [""] * 23 + ["x"],  # extra column that is not an empty trailing field
        [""] * 25,  # more than one trailing empty field
    ],
)
def test_read_journal_rejects_wrong_row_width(tmp_path: Path, values: list[str]) -> None:
    path = tmp_path / "journal.csv"
    text = make_csv([[""] * 23])
    write_csv(str(path), text)
    # Replace the single data row with a malformed-width row.
    lines = text.splitlines()
    lines[1] = ";".join(values)
    write_csv(str(path), "\n".join(lines) + "\n")

    with pytest.raises(JournalRowError, match="expected 23 fields"):
        read_journal(path)


@pytest.mark.unit
def test_read_journal_rejects_blank_line(tmp_path: Path) -> None:
    path = tmp_path / "journal.csv"
    text = make_csv([ROW_BANK_CHARGE])
    lines = text.splitlines()
    lines.insert(1, "")
    write_csv(str(path), "\n".join(lines) + "\n")

    with pytest.raises(JournalRowError, match="blank line"):
        read_journal(path)


@pytest.mark.unit
def test_read_journal_rejects_malformed_amount_with_ordinal(tmp_path: Path) -> None:
    path = tmp_path / "journal.csv"
    first = make_row({Column.AMOUNT.value: "10,00"})
    second = make_row({Column.AMOUNT.value: "12.34"})
    write_csv(str(path), make_csv([first, second]))

    with pytest.raises(JournalRowError, match="row 2") as exc_info:
        read_journal(path)
    assert exc_info.value.ordinal == 2


@pytest.mark.unit
def test_read_journal_rejects_malformed_date(tmp_path: Path) -> None:
    path = tmp_path / "journal.csv"
    row = make_row({Column.DOCUMENT_DATE.value: "2026-01-15"})
    write_csv(str(path), make_csv([row]))

    with pytest.raises(JournalRowError, match="Unexpected date format"):
        read_journal(path)


@pytest.mark.unit
def test_read_journal_preserves_quotes_in_text(tmp_path: Path) -> None:
    path = tmp_path / "journal.csv"
    # Mid-field quotes are data, not a quoting construct (handoff §4).
    row = make_row({Column.TEXT.value: 'Foerderung "UBIT"'})
    write_csv(str(path), make_csv([row]))

    journal = read_journal(path)

    assert journal.entries[0].raw_value(Column.TEXT) == 'Foerderung "UBIT"'


@pytest.mark.unit
def test_read_journal_preserves_blank_vs_zero_percent(tmp_path: Path) -> None:
    path = tmp_path / "journal.csv"
    blank = make_row({Column.TAX_PERCENT.value: ""})
    zero = make_row({Column.TAX_PERCENT.value: "0"})
    write_csv(str(path), make_csv([blank, zero]))

    journal = read_journal(path)

    assert journal.entries[0].tax_percent is None
    assert journal.entries[1].tax_percent == Decimal(0)


@pytest.mark.unit
def test_read_journal_records_sha256_of_source_bytes(tmp_path: Path) -> None:
    path = tmp_path / "journal.csv"
    write_csv(str(path), make_csv([ROW_BANK_CHARGE]))

    journal = read_journal(path)

    assert journal.source_sha256 == hashlib.sha256(path.read_bytes()).hexdigest()


@pytest.mark.unit
def test_read_journal_maps_all_columns(tmp_path: Path) -> None:
    path = tmp_path / "journal.csv"
    write_csv(str(path), make_csv([ROW_BANK_CHARGE]))

    journal = read_journal(path)

    assert journal.entries[0].raw == dict(zip(journal.columns, ROW_BANK_CHARGE, strict=True))
    assert column("Betrag") is Column.AMOUNT
