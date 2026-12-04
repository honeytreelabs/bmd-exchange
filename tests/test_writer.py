"""Unit tests for the journal writer and read/write round-trips."""

import os
import stat
import tempfile
from pathlib import Path

import pytest

from bmd_exchange.csv_io import read_journal, render_journal, write_journal
from bmd_exchange.model import Column, Journal, JournalEntry
from tests.helpers import make_csv, make_row, write_csv

ROW_BANK_CHARGE = make_row(
    {
        Column.ACCOUNT.value: "7790",
        Column.COUNTER_ACCOUNT.value: "2800",
        Column.AMOUNT.value: "23,20",
    }
)


def read_synthetic(rows: list[list[str]], *, trailing_separator: bool = True) -> Journal:
    """Parse synthetic journal rows by round-tripping them through a temp file.

    :param rows: data rows as lists of field values.
    :param trailing_separator: whether lines end with a trailing separator.
    :returns: the parsed journal.
    """
    # Helpers.write_csv needs a str path; a fixed temp file keeps this simple.
    path = Path(tempfile.gettempdir()) / "bmd-exchange-test-synthetic.csv"
    write_csv(str(path), make_csv(rows, trailing_separator=trailing_separator))
    return read_journal(path)


@pytest.mark.unit
def test_render_journal_reproduces_header_and_rows() -> None:
    journal = read_synthetic([ROW_BANK_CHARGE])

    text = render_journal(journal)

    lines = text.splitlines()
    assert lines[0] == ";".join(column.value for column in journal.columns) + ";"
    assert lines[1].split(";") == [*ROW_BANK_CHARGE, ""]


@pytest.mark.unit
def test_render_journal_can_omit_trailing_separator() -> None:
    journal = read_synthetic([ROW_BANK_CHARGE])

    text = render_journal(journal, trailing_separator=False)

    assert text.splitlines()[0].endswith("AD")
    assert not text.splitlines()[0].endswith(";")


@pytest.mark.unit
def test_write_journal_round_trips_synthetic_data(tmp_path: Path) -> None:
    source = tmp_path / "source.csv"
    target = tmp_path / "target.csv"
    write_csv(str(source), make_csv([ROW_BANK_CHARGE, make_row({Column.AMOUNT.value: "-23,20"})]))
    journal = read_journal(source)

    write_journal(journal, target)
    reread = read_journal(target)

    assert reread.trailing_separator == journal.trailing_separator
    assert [entry.raw for entry in reread.entries] == [entry.raw for entry in journal.entries]
    assert [entry.amount for entry in reread.entries] == [entry.amount for entry in journal.entries]


@pytest.mark.unit
def test_write_journal_round_trips_windows_1252_encoding(tmp_path: Path) -> None:
    source = tmp_path / "source.csv"
    target = tmp_path / "target.csv"
    row = make_row({Column.TEXT.value: "Foerderung \u00d6sterreich"})
    write_csv(str(source), make_csv([row]))
    source.write_bytes(source.read_text(encoding="utf-8").encode("cp1252"))
    journal = read_journal(source)
    assert journal.encoding == "cp1252"

    write_journal(journal, target)
    reread = read_journal(target)

    assert reread.encoding == "cp1252"
    assert reread.entries[0].raw_value(Column.TEXT) == "Foerderung \u00d6sterreich"


@pytest.mark.unit
def test_write_journal_readds_utf8_bom(tmp_path: Path) -> None:
    target = tmp_path / "target.csv"
    path = tmp_path / "bom.csv"
    row = make_row({Column.AMOUNT.value: "1,00"})
    path.write_bytes(make_csv([row]).encode("utf-8-sig"))
    journal = read_journal(path)
    assert journal.encoding == "utf-8-sig"

    write_journal(journal, target)
    data = target.read_bytes()

    assert data.startswith(b"\xef\xbb\xbf")
    assert read_journal(target).entries[0].amount is not None


@pytest.mark.unit
def test_write_journal_writes_bomless_utf8_without_bom(tmp_path: Path) -> None:
    """A BOM-less UTF-8 source must round-trip BOM-less."""
    path = tmp_path / "journal.csv"
    target = tmp_path / "target.csv"
    row = make_row({Column.AMOUNT.value: "1,00"})
    path.write_bytes(make_csv([row]).encode("utf-8"))
    journal = read_journal(path)
    assert journal.encoding == "utf-8"

    write_journal(journal, target)

    assert not target.read_bytes().startswith(b"\xef\xbb\xbf")
    assert read_journal(target).encoding == "utf-8"


@pytest.mark.unit
def test_failed_export_preserves_existing_destination(tmp_path: Path) -> None:
    """An unencodable character must leave the previous export untouched."""
    path = tmp_path / "journal.csv"
    good = make_row({Column.TEXT.value: "Bankgebuehr"})
    write_csv(str(path), make_csv([good]))
    original_bytes = path.read_bytes()
    # Build a journal whose text cannot be encoded with its cp1252 metadata.
    bad_raw = {column.value: "" for column in Column}
    bad_raw[Column.TEXT.value] = "\u4e2d"  # not representable in Windows-1252
    bad_journal = Journal(entries=(JournalEntry(record_ordinal=1, raw=bad_raw),), encoding="cp1252", delimiter=";")

    with pytest.raises(UnicodeEncodeError):
        write_journal(bad_journal, path)

    assert path.read_bytes() == original_bytes
    assert not list(tmp_path.glob("*.tmp"))
    assert not list(tmp_path.glob(".*.staging"))


@pytest.mark.unit
def test_failed_replacement_preserves_existing_destination(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A failure during replacement itself must also leave the target intact."""
    path = tmp_path / "journal.csv"
    write_csv(str(path), make_csv([make_row({Column.AMOUNT.value: "1,00"})]))
    original_bytes = path.read_bytes()
    journal = read_journal(path)

    def broken_replace(self: Path, other: Path) -> None:  # noqa: ARG001
        raise OSError("injected replacement failure")

    monkeypatch.setattr(Path, "replace", broken_replace)
    with pytest.raises(OSError, match="injected replacement failure"):
        write_journal(journal, path)

    assert path.read_bytes() == original_bytes
    assert not list(tmp_path.glob("*.tmp"))
    assert not list(tmp_path.glob(".*.staging"))


@pytest.mark.unit
def test_replacement_failure_does_not_close_reused_descriptors(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Cleanup after fdopen must not close the (possibly reused) descriptor."""
    path = tmp_path / "journal.csv"
    write_csv(str(path), make_csv([make_row({Column.AMOUNT.value: "1,00"})]))
    journal = read_journal(path)

    def broken_replace(self: Path, other: Path) -> None:  # noqa: ARG001
        raise OSError("injected replacement failure")

    closed: list[int] = []
    real_close = os.close

    def spying_close(descriptor: int) -> None:
        closed.append(descriptor)
        real_close(descriptor)

    monkeypatch.setattr(Path, "replace", broken_replace)
    monkeypatch.setattr(os, "close", spying_close)
    with pytest.raises(OSError, match="injected replacement failure"):
        write_journal(journal, path)

    # fdopen had already taken ownership; closing the raw descriptor here
    # could hit an unrelated file whose descriptor number was reused.
    assert closed == []
    assert not list(tmp_path.glob("*.tmp"))
    assert not list(tmp_path.glob(".*.staging"))


@pytest.mark.unit
def test_early_failure_closes_still_owned_descriptor(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A failure before fdopen must clean up the descriptor it still owns."""
    target = tmp_path / "journal.csv"
    write_csv(str(target), make_csv([make_row({Column.AMOUNT.value: "1,00"})]))
    journal = read_journal(target)

    def broken_fchmod(descriptor: int, mode: int) -> None:  # noqa: ARG001
        raise OSError("injected fchmod failure")

    closed: list[int] = []
    real_close = os.close

    def spying_close(descriptor: int) -> None:
        closed.append(descriptor)
        real_close(descriptor)

    monkeypatch.setattr(os, "fchmod", broken_fchmod)
    monkeypatch.setattr(os, "close", spying_close)

    with pytest.raises(OSError, match="injected fchmod failure"):
        write_journal(journal, target)

    assert len(closed) == 1
    assert not list(tmp_path.glob("*.tmp"))
    assert not list(tmp_path.glob(".*.staging"))


@pytest.mark.unit
def test_write_journal_does_not_modify_process_umask(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The umask probe window must be gone: os.umask is never called."""

    def broken_umask(mask: int) -> int:  # noqa: ARG001
        raise AssertionError("os.umask must not be called during export")

    monkeypatch.setattr(os, "umask", broken_umask)
    target = tmp_path / "journal.csv"
    write_csv(str(target), make_csv([make_row({Column.AMOUNT.value: "1,00"})]))
    journal = read_journal(target)

    # Must not raise the AssertionError from the patched os.umask.
    write_journal(journal, target)


@pytest.mark.unit
def test_staging_file_is_private_until_publication(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Staging bytes must be unreachable in a shared export directory."""
    target = tmp_path / "new-journal.csv"
    journal = Journal(entries=(), encoding="utf-8", delimiter=";")
    observed: dict[str, int] = {}
    real_replace = Path.replace

    def spying_replace(self: Path, other: Path) -> None:
        observed["file_mode"] = stat.S_IMODE(self.stat().st_mode)
        observed["dir_mode"] = stat.S_IMODE(self.parent.stat().st_mode)
        real_replace(self, other)

    monkeypatch.setattr(Path, "replace", spying_replace)
    write_journal(journal, target)

    # The file carries the umask-filtered final mode, but sits inside a
    # private directory, so group members cannot modify it pre-publication.
    umask = os.umask(0)
    os.umask(umask)
    assert observed["file_mode"] == 0o666 & ~umask
    assert observed["dir_mode"] == 0o700
    assert stat.S_IMODE(target.stat().st_mode) == 0o666 & ~umask


@pytest.mark.unit
def test_staging_directory_usable_under_restrictive_umask(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Regression: umask 0177 must not strip the staging directory's search bit."""
    target = tmp_path / "journal.csv"  # fresh destination: umask decides the file mode
    journal = Journal(entries=(), encoding="utf-8", delimiter=";")
    observed: dict[str, int] = {}
    real_replace = Path.replace

    def spying_replace(self: Path, other: Path) -> None:
        observed["dir_mode"] = stat.S_IMODE(self.parent.stat().st_mode)
        real_replace(self, other)

    monkeypatch.setattr(Path, "replace", spying_replace)
    old_umask = os.umask(0o177)
    try:
        write_journal(journal, target)
    finally:
        os.umask(old_umask)

    assert observed["dir_mode"] == 0o700
    assert stat.S_IMODE(target.stat().st_mode) == 0o600  # umask applied to the file
    assert not list(tmp_path.glob(".*.staging"))


@pytest.mark.unit
def test_failed_chmod_leaves_no_staging_directory(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Regression: a chmod failure between mkdir and open must clean up the dir."""
    target = tmp_path / "journal.csv"
    journal = Journal(entries=(), encoding="utf-8", delimiter=";")

    def broken_chmod(path: Path, mode: int) -> None:  # noqa: ARG001
        raise PermissionError("injected chmod failure")

    monkeypatch.setattr(Path, "chmod", broken_chmod)

    with pytest.raises(PermissionError, match="injected chmod failure"):
        write_journal(journal, target)

    assert not list(tmp_path.glob(".*.staging"))


@pytest.mark.unit
def test_write_journal_preserves_existing_permissions(tmp_path: Path) -> None:
    """Replacing a journal must not change its permission bits."""
    path = tmp_path / "journal.csv"
    write_csv(str(path), make_csv([make_row({Column.AMOUNT.value: "1,00"})]))
    path.chmod(0o640)
    journal = read_journal(path)

    write_journal(journal, path)

    assert stat.S_IMODE(path.stat().st_mode) == 0o640


@pytest.mark.unit
def test_write_journal_new_file_gets_umask_default_permissions(tmp_path: Path) -> None:
    """A new journal must be group/other-readable per umask, not mkstemp's 0600."""
    target = tmp_path / "new-journal.csv"
    journal = Journal(entries=(), encoding="utf-8", delimiter=";")

    write_journal(journal, target)

    umask = os.umask(0)
    os.umask(umask)
    assert stat.S_IMODE(target.stat().st_mode) == 0o666 & ~umask


@pytest.mark.unit
def test_render_journal_quotes_fields_containing_delimiter() -> None:
    row = make_row({Column.TEXT.value: "Zins; Gebuehr"})
    journal = read_synthetic([row])

    text = render_journal(journal)

    assert '"Zins; Gebuehr"' in text


@pytest.mark.unit
def test_render_journal_defaults_to_journal_metadata() -> None:
    journal = read_synthetic([ROW_BANK_CHARGE], trailing_separator=False)

    text = render_journal(journal)

    assert not text.splitlines()[0].endswith(";")
