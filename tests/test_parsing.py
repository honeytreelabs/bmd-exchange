"""Unit tests for the strict field parsers."""

from datetime import date
from decimal import Decimal

import pytest

from bmd_exchange.parsing import parse_amount, parse_date


@pytest.mark.unit
@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("", None),
        ("   ", None),
        ("0", Decimal("0")),
        ("0,00", Decimal("0.00")),
        ("23,20", Decimal("23.20")),
        ("104315,94", Decimal("104315.94")),
        ("-1200,56", Decimal("-1200.56")),
        ("+1200,56", Decimal("1200.56")),
        # Trailing minus (not observed in the reference export, but supported)
        ("1200,56-", Decimal("-1200.56")),
        ("1.200,56-", Decimal("-1200.56")),
        # Thousands separators
        ("1.234.567,89", Decimal("1234567.89")),
        ("1.200,00", Decimal("1200.00")),
    ],
)
def test_parse_amount_yields_exact_decimal(raw: str, expected: Decimal | None) -> None:
    assert parse_amount(raw) == expected


@pytest.mark.unit
@pytest.mark.parametrize(
    "raw",
    [
        "12.34",  # ambiguous: not a valid thousands grouping
        "1,2,3",
        "1.23.456",
        "abc",
        "-",
        "--",
        "1--",
        "12,34,",
        "1 200",
        "+123,45-",  # conflicting signs
        "-1200,56-",  # duplicate signs
    ],
)
def test_parse_amount_rejects_malformed_values(raw: str) -> None:
    with pytest.raises(ValueError, match="Unexpected amount format"):
        parse_amount(raw)


@pytest.mark.unit
def test_parse_amount_distinguishes_blank_and_zero() -> None:
    assert parse_amount("") is None
    assert parse_amount("0,00") == Decimal("0.00")


@pytest.mark.unit
def test_parse_amount_is_exact_beyond_default_context_precision() -> None:
    """Unary minus on a Decimal rounds to the context; string folding must not."""
    raw = "1234567890123456789012345678,91-"

    parsed = parse_amount(raw)

    assert parsed == Decimal("-1234567890123456789012345678.91")
    assert str(parsed) == "-1234567890123456789012345678.91"


@pytest.mark.unit
@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("", None),
        ("01.01.2026", date(2026, 1, 1)),
        ("31.12.2025", date(2025, 12, 31)),
    ],
)
def test_parse_date_yields_date(raw: str, expected: date | None) -> None:
    assert parse_date(raw) == expected


@pytest.mark.unit
@pytest.mark.parametrize(
    "raw",
    [
        "2026-01-01",  # ISO format is not accepted
        "1.1.2026",  # day/month must be zero-padded
        "31.02.2026",  # invalid calendar date
        "01.01.26",
        "abc",
    ],
)
def test_parse_date_rejects_malformed_values(raw: str) -> None:
    with pytest.raises(ValueError, match="Unexpected date format"):
        parse_date(raw)
