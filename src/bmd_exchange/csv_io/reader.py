"""Strict reader for BMD NTCS FIBU journal CSV exports."""

import codecs
import csv
import hashlib
import io
from collections.abc import Sequence
from pathlib import Path

from bmd_exchange.exceptions import JournalFormatError, JournalHeaderError, JournalRowError
from bmd_exchange.model import Column, Journal, JournalEntry
from bmd_exchange.parsing import parse_amount, parse_date


def _canonical_encoding_name(encoding: str) -> str:
    """Resolve a codec alias to its canonical Python name.

    Alias-insensitive matching matters for BOM behaviour: ``"UTF_8_SIG"`` and
    ``"utf-8-sig"`` denote the same codec, and only the canonical name makes
    the BOM re-adding property visible to the writer.

    :param encoding: codec name or alias (e.g. ``"UTF_8_SIG"``, ``"cp1252"``).
    :returns: canonical codec name (e.g. ``"utf-8-sig"``, ``"cp1252"``).
    :raises LookupError: if no codec with that name or alias exists.
    """
    return codecs.lookup(encoding).name


#: Reference export uses semicolons with a trailing separator (handoff §4a).
DEFAULT_DELIMITER = ";"

#: The reference export is Windows-1252 without BOM. Candidates are tried
#: strictly, in order. A UTF-8 BOM is detected separately from the candidates
#: so that a BOM-less UTF-8 file is recorded as ``utf-8`` (a ``utf-8-sig``
#: codec would re-add a BOM on write).
DEFAULT_ENCODING_CANDIDATES: tuple[str, ...] = ("utf-8", "cp1252")


def read_journal(
    path: Path | str,
    *,
    delimiter: str = DEFAULT_DELIMITER,
    encoding_candidates: Sequence[str] = DEFAULT_ENCODING_CANDIDATES,
) -> Journal:
    """Read a BMD journal CSV file strictly.

    The header must match the canonical column names and order exactly; a
    single trailing empty field (trailing separator, handoff §4a) is tolerated
    on the header and on data rows, but any other width mismatch is rejected.
    Amounts and dates are parsed strictly; identifiers stay strings. Original
    file bytes are hashed for traceability.

    :param path: path of the journal CSV file.
    :param delimiter: field delimiter used by the export.
    :param encoding_candidates: encodings tried in order, each strictly
        (no silent replacement characters). A leading UTF-8 BOM selects
        ``utf-8-sig`` regardless of the candidates.
    :returns: the parsed :class:`~bmd_exchange.model.Journal`.
    :raises JournalHeaderError: if the file is empty, the header does not
        match the expected schema, or the header is malformed CSV.
    :raises JournalRowError: if a data row has an unexpected width, is blank,
        contains malformed CSV, or contains an unparsable date or amount.
    :raises JournalFormatError: if the file cannot be decoded with any of the
        candidate encodings.
    """
    file_path = Path(path)
    data = file_path.read_bytes()
    text, encoding = _decode(data, encoding_candidates)
    trailing_separator, entries = _parse(text, delimiter)
    return Journal(
        entries=tuple(entries),
        encoding=encoding,
        delimiter=delimiter,
        trailing_separator=trailing_separator,
        source_name=file_path.name,
        source_sha256=hashlib.sha256(data).hexdigest(),
    )


def _decode(data: bytes, encoding_candidates: Sequence[str]) -> tuple[str, str]:
    """Decode raw file bytes by trying each candidate strictly.

    :param data: raw file content.
    :param encoding_candidates: encodings tried in order.
    :returns: tuple of decoded text and the encoding to record for writing.
    :raises JournalFormatError: if no candidate decodes the file strictly.
    """
    if data.startswith(codecs.BOM_UTF8):
        try:
            return data.decode("utf-8-sig", errors="strict"), "utf-8-sig"
        except UnicodeDecodeError as exc:
            raise JournalFormatError("journal has a UTF-8 BOM but is not valid UTF-8") from exc
    for encoding in encoding_candidates:
        # A BOM-less source must never be tagged ``utf-8-sig``: that codec
        # would re-add a BOM when the journal is written back out. Resolve
        # aliases (e.g. ``UTF_8_SIG``) first so the decision is name-agnostic.
        canonical = _canonical_encoding_name(encoding)
        if canonical == "utf-8-sig":
            canonical = "utf-8"
        try:
            return data.decode(encoding, errors="strict"), canonical
        except UnicodeDecodeError:
            continue
    raise JournalFormatError(f"cannot decode journal with any of: {', '.join(encoding_candidates)}")


def _parse(text: str, delimiter: str) -> tuple[bool, list[JournalEntry]]:
    """Parse decoded journal text into entries.

    :param text: decoded CSV content.
    :param delimiter: field delimiter used by the export.
    :returns: tuple of trailing-separator flag and parsed entries.
    :raises JournalHeaderError: if the header does not match the schema or is
        malformed CSV.
    :raises JournalRowError: if a data row violates the schema or is malformed
        CSV.
    """
    expected = tuple(column.value for column in Column)
    reader = csv.reader(io.StringIO(text, newline=""), delimiter=delimiter, strict=True)
    try:
        header = next(reader, None)
    except csv.Error as exc:
        raise JournalHeaderError(f"malformed CSV header: {exc}") from exc
    if header is None:
        raise JournalHeaderError("journal file is empty")

    trailing_separator = bool(header) and header[-1] == "" and tuple(header[:-1]) == expected
    if not trailing_separator and tuple(header) != expected:
        raise JournalHeaderError(
            f"unexpected header: {header!r} (expected {expected!r}, optionally plus a trailing empty field)"
        )

    base_width = len(expected)
    entries: list[JournalEntry] = []
    while True:
        ordinal = len(entries) + 1
        try:
            values = next(reader)
        except StopIteration:
            break
        except csv.Error as exc:
            raise JournalRowError(ordinal, f"malformed CSV: {exc}") from exc
        row = list(values)
        if not row:
            raise JournalRowError(ordinal, "blank line")
        # Tolerate exactly one trailing empty field (handoff §4a, option 2);
        # the reader must not depend on the separator being present or absent.
        if len(row) == base_width + 1 and row[-1] == "":
            row.pop()
        if len(row) != base_width:
            raise JournalRowError(ordinal, f"expected {base_width} fields, got {len(values)}")
        raw = dict(zip(expected, row, strict=True))
        try:
            document_date = parse_date(raw[Column.DOCUMENT_DATE.value])
            amount = parse_amount(raw[Column.AMOUNT.value])
        except ValueError as exc:
            raise JournalRowError(ordinal, str(exc)) from exc
        entries.append(JournalEntry(record_ordinal=ordinal, raw=raw, document_date=document_date, amount=amount))
    return trailing_separator, entries
