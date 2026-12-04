"""Factories for synthetic journal CSV content used in tests."""

import csv
import io
from collections.abc import Mapping, Sequence
from pathlib import Path

from bmd_exchange.model import Column


def make_row(values: Mapping[str, str] | None = None) -> list[str]:
    """Build a 23-field journal row, blank by default.

    :param values: overrides keyed by column name (e.g. ``"Betrag"``).
    :returns: the row as a list of field values in canonical column order.
    """
    raw = {column.value: "" for column in Column}
    if values:
        raw.update(values)
    return [raw[column.value] for column in Column]


def make_csv(
    rows: Sequence[Sequence[str]],
    *,
    trailing_separator: bool = True,
    delimiter: str = ";",
) -> str:
    """Render synthetic journal CSV text with the canonical header.

    :param rows: data rows as lists of field values.
    :param trailing_separator: whether to terminate every line with an
        additional empty field (as the reference export does).
    :param delimiter: field delimiter.
    :returns: CSV text including the header and a trailing newline.
    """
    lines = [[column.value for column in Column], *rows]
    if trailing_separator:
        lines = [[*line, ""] for line in lines]
    # Serialize through the real csv writer so fields containing delimiters
    # or quotes end up properly quoted.
    stream = io.StringIO()
    writer = csv.writer(stream, delimiter=delimiter, lineterminator="\n", quoting=csv.QUOTE_MINIMAL)
    writer.writerows(lines)
    return stream.getvalue()


def write_csv(path: Path | str, text: str) -> None:
    """Write CSV text to a file with LF line endings.

    :param path: target file path.
    :param text: CSV text (LF-terminated lines).
    """
    Path(path).write_text(text, encoding="utf-8", newline="")


def column(name: str) -> Column:
    """Look up a :class:`Column` member by its header name.

    :param name: header name, e.g. ``"Betrag"``.
    :returns: the matching column.
    """
    return Column(name)
