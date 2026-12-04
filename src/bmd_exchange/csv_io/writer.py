"""Writer producing BMD-compatible journal CSV output."""

import contextlib
import csv
import io
import os
import secrets
import stat
from pathlib import Path

from bmd_exchange.model import Journal


def render_journal(
    journal: Journal,
    *,
    delimiter: str | None = None,
    trailing_separator: bool | None = None,
    line_terminator: str = "\n",
) -> str:
    """Render a journal to CSV text.

    Values are taken verbatim from each entry's raw fields; parsed values are
    never re-serialised, guaranteeing lossless round-trips. Fields containing
    the delimiter, quotes or line terminators are quoted per RFC 4180
    (``csv.QUOTE_MINIMAL``); note that this may differ byte-wise from the
    source export, which leaves mid-field quotes unquoted.

    :param journal: journal to render.
    :param delimiter: field delimiter; defaults to the journal's delimiter.
    :param trailing_separator: whether to terminate every line with an
        additional empty field; defaults to the journal's own flag.
    :param line_terminator: line terminator (the reference export uses LF).
    :returns: CSV text including the header and all rows.
    """
    effective_delimiter = journal.delimiter if delimiter is None else delimiter
    effective_trailing = journal.trailing_separator if trailing_separator is None else trailing_separator
    stream = io.StringIO()
    writer = csv.writer(
        stream, delimiter=effective_delimiter, lineterminator=line_terminator, quoting=csv.QUOTE_MINIMAL
    )
    columns = journal.columns
    header = [column.value for column in columns]
    if effective_trailing:
        header.append("")
    writer.writerow(header)
    for entry in journal.entries:
        row = [entry.raw_value(column) for column in columns]
        if effective_trailing:
            row.append("")
        writer.writerow(row)
    return stream.getvalue()


def write_journal(
    journal: Journal,
    path: Path | str,
    *,
    encoding: str | None = None,
    delimiter: str | None = None,
    trailing_separator: bool | None = None,
    line_terminator: str = "\n",
) -> None:
    """Write a journal to a CSV file, defaulting to its own metadata.

    The CSV text is fully rendered and encoded *before* the destination is
    touched, and the result is written to a staging file inside a private
    (mode ``0o700``) directory on the destination's filesystem, which
    atomically replaces the destination on success. A failure (e.g. an
    unencodable character or a full disk) therefore leaves any existing
    destination file untouched, and the not-yet-published staging bytes are
    unreachable for other users even in shared export directories. An
    existing destination's permission bits are preserved across the
    replacement; a new file gets the default permissions implied by the
    process umask (applied by the OS at creation time, so the process umask
    itself is never modified).

    :param journal: journal to write.
    :param path: target file path.
    :param encoding: output encoding; defaults to the journal's encoding.
        ``utf-8-sig`` re-adds a BOM if one was present in the source, while a
        recorded ``utf-8`` writes BOM-less output.
    :param delimiter: field delimiter; defaults to the journal's delimiter.
    :param trailing_separator: whether to terminate every line with an
        additional empty field; defaults to the journal's own flag.
    :param line_terminator: line terminator (the reference export uses LF).
    :raises UnicodeEncodeError: if the content cannot be encoded with the
        effective encoding. The destination is left unchanged.
    """
    text = render_journal(
        journal, delimiter=delimiter, trailing_separator=trailing_separator, line_terminator=line_terminator
    )
    payload = text.encode(encoding or journal.encoding)
    target = Path(path)
    descriptor, staging = _create_staging_file(target)
    # Ownership of the descriptor moves to the file object once fdopen
    # succeeds; afterwards the raw descriptor must never be closed again
    # (its number may already belong to an unrelated file).
    owns_descriptor = True
    try:
        try:
            mode = stat.S_IMODE(target.stat().st_mode)
        except FileNotFoundError:
            pass  # new destination: the OS applied the umask at creation time
        else:
            os.fchmod(descriptor, mode)
        with os.fdopen(descriptor, "wb") as stream:
            owns_descriptor = False
            stream.write(payload)
        staging.replace(target)
    except BaseException:
        if owns_descriptor:
            with contextlib.suppress(OSError):
                os.close(descriptor)
        staging.unlink(missing_ok=True)
        with contextlib.suppress(OSError):
            staging.parent.rmdir()
        raise
    with contextlib.suppress(OSError):
        staging.parent.rmdir()  # empty after the successful replacement


def _create_staging_file(target: Path) -> tuple[int, Path]:
    """Create a staging file next to *target* without touching the umask.

    The file is created inside a fresh private directory (mode ``0o700``,
    set explicitly after creation so a restrictive umask cannot strip the
    owner's search bit) on the destination's filesystem, so the kernel can
    apply the intended final mode (umask-filtered ``0o666``) while the bytes
    stay inaccessible to other users until publication. The directory name is randomised and the
    file opened exclusively, so concurrent writers cannot collide.

    :param target: destination path; the staging directory is created in its
        directory (same filesystem, so the final replacement is atomic).
    :returns: tuple of the file descriptor and the staging path.
    :raises OSError: if no unique staging directory could be created.
    """
    for _ in range(100):
        staging_dir = target.parent / f".{target.name}.{secrets.token_hex(8)}.staging"
        try:
            staging_dir.mkdir(mode=0o700)
        except FileExistsError:
            continue
        break
    else:
        raise OSError(f"could not create a unique staging directory next to {target}")
    staging = staging_dir / "journal.csv"
    try:
        # Create mode is umask-filtered, so a restrictive umask (e.g. 0177)
        # can strip the owner's search bit and make the directory unusable.
        # Set the final mode explicitly; the umask stays in effect for the
        # staging file itself.
        staging_dir.chmod(0o700)
        descriptor = os.open(staging, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o666)
    except BaseException:
        with contextlib.suppress(OSError):
            staging_dir.rmdir()
        raise
    return descriptor, staging
