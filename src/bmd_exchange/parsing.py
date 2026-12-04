"""Strict field parsers for BMD journal values (Austrian/German conventions)."""

import re
from datetime import date
from decimal import Decimal

# Integer part either plain or with period-grouped thousands, plus optional
# comma fraction. Enforced in addition to the transformations below so that
# ambiguous formats (e.g. ``12.34``) are rejected instead of guessed.
_AMOUNT_RE = re.compile(r"[+-]?(?:[0-9]+|[0-9]{1,3}(?:\.[0-9]{3})+)(?:,[0-9]+)?")
_DATE_RE = re.compile(r"[0-9]{2}\.[0-9]{2}\.[0-9]{4}")


def parse_amount(raw: str) -> Decimal | None:
    """Parse a BMD journal amount into an exact :class:`~decimal.Decimal`.

    Handles the conventions of the reference export: comma decimal separator,
    optional period-grouped thousands separators, and leading (``-1234,56``)
    as well as trailing (``1234,56-``) minus signs. The value must carry at
    most one sign; a leading sign combined with a trailing minus (e.g.
    ``+123,45-``) is rejected. Blank values map to ``None`` so that blank and
    zero remain distinguishable.

    The sign is folded into the decimal string before construction, so the
    result is exact regardless of the active :mod:`~decimal` context.

    :param raw: raw field value.
    :returns: parsed amount, or ``None`` for blank fields.
    :raises ValueError: if the value is non-blank but not a valid amount.
    """
    text = raw.strip()
    if not text:
        return None
    negative = text.endswith("-")
    if negative:
        text = text[:-1].strip()
    if not text:
        raise ValueError(f"Unexpected amount format: {raw!r}")
    if negative and text.startswith(("-", "+")):
        # A trailing minus combined with a leading sign means duplicate or
        # conflicting signs; a leading sign alone is fine.
        raise ValueError(f"Unexpected amount format: {raw!r}")
    if not _AMOUNT_RE.fullmatch(text):
        raise ValueError(f"Unexpected amount format: {raw!r}")
    if text.startswith("+"):
        text = text[1:]
    # Convert Austrian conventions to Decimal syntax (comma fraction, no
    # thousands separators), fold the sign into the string, then construct:
    # Decimal-from-string is exact, while unary minus on a Decimal would round
    # to the active context's precision.
    value = text.replace(".", "").replace(",", ".")
    return Decimal(("-" if negative else "") + value)


def parse_date(raw: str) -> date | None:
    """Parse a ``DD.MM.YYYY`` BMD journal date.

    :param raw: raw field value.
    :returns: parsed date, or ``None`` for blank fields.
    :raises ValueError: if the value is non-blank but not a valid date.
    """
    text = raw.strip()
    if not text:
        return None
    if not _DATE_RE.fullmatch(text):
        raise ValueError(f"Unexpected date format: {raw!r}")
    day, month, year = (int(part) for part in text.split("."))
    try:
        return date(year, month, day)
    except ValueError as exc:
        raise ValueError(f"Unexpected date format: {raw!r}") from exc
