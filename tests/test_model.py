"""Unit tests for the journal model's immutability guarantees."""

import copy
import dataclasses
import json
from decimal import Decimal

import pytest

from bmd_exchange.model import Column, Journal, JournalEntry
from bmd_exchange.model.frozen_mapping import FrozenMapping


def make_entry(amount: str) -> JournalEntry:
    """Build a single entry with the given raw amount.

    :param amount: raw ``Betrag`` value.
    :returns: a journal entry with only the amount field populated.
    """
    raw = {column.value: "" for column in Column}
    raw[Column.AMOUNT.value] = amount
    return JournalEntry(record_ordinal=1, raw=raw, amount=Decimal(amount.replace(",", ".")))


@pytest.mark.unit
def test_entry_raw_mapping_is_immutable() -> None:
    entry = make_entry("10,00")

    with pytest.raises(TypeError):
        entry.raw[Column.AMOUNT.value] = "99,00"  # ty: ignore[invalid-assignment]

    assert entry.raw_value(Column.AMOUNT) == "10,00"
    assert entry.amount == Decimal("10.00")


@pytest.mark.unit
def test_entry_snapshot_prevents_raw_and_parsed_values_diverging() -> None:
    """Mutating the mapping passed to the constructor must not leak in."""
    raw: dict[str, str] = {column.value: "" for column in Column}
    raw[Column.AMOUNT.value] = "10,00"
    entry = JournalEntry(record_ordinal=1, raw=raw, amount=Decimal("10.00"))

    raw[Column.AMOUNT.value] = "99,00"

    assert entry.raw_value(Column.AMOUNT) == "10,00"


@pytest.mark.unit
def test_journal_total_amount_matches_exported_raw_values() -> None:
    journal = Journal(entries=(make_entry("10,00"), make_entry("-3,50")))

    assert journal.total_amount() == Decimal("6.50")


@pytest.mark.unit
def test_entry_supports_dataclasses_asdict() -> None:
    """asdict keeps the immutable mapping type; raw stays unmodifiable."""
    entry = make_entry("10,00")

    result = dataclasses.asdict(entry)

    assert type(result["raw"]) is FrozenMapping
    assert result["raw"][Column.AMOUNT.value] == "10,00"
    assert result["amount"] == Decimal("10.00")
    # The stored snapshot itself must still be immutable.
    with pytest.raises(TypeError):
        entry.raw[Column.AMOUNT.value] = "99,00"  # ty: ignore[invalid-assignment]


@pytest.mark.unit
def test_deepcopied_entry_keeps_raw_immutable() -> None:
    """Regression: deepcopy bypasses __post_init__; raw must stay frozen."""
    raw: dict[str, str] = {column.value: "" for column in Column}
    raw[Column.AMOUNT.value] = "10,00"
    entry = JournalEntry(record_ordinal=1, raw=raw, amount=Decimal("10.00"))
    journal = Journal(entries=(entry,))

    copied_entry = copy.deepcopy(entry)
    copied_journal = copy.deepcopy(journal)

    assert type(copied_entry.raw) is FrozenMapping
    with pytest.raises(TypeError):
        copied_entry.raw[Column.AMOUNT.value] = "99,00"  # ty: ignore[invalid-assignment]
    with pytest.raises(TypeError):
        copied_journal.entries[0].raw[Column.AMOUNT.value] = "99,00"  # ty: ignore[invalid-assignment]
    assert Journal(entries=(copied_entry,)).total_amount() == Decimal("10.00")
    assert copied_journal.total_amount() == Decimal("10.00")


@pytest.mark.unit
def test_as_serializable_yields_plain_dicts_for_json() -> None:
    """Explicit serialisation boundary: plain dicts, JSON-safe when blank."""
    entry = make_entry("10,00")

    result = entry.as_serializable()

    assert type(result["raw"]) is dict
    assert result["raw"][Column.AMOUNT.value] == "10,00"
    assert result["amount"] == Decimal("10.00")


@pytest.mark.unit
def test_as_serializable_of_entry_with_blank_fields_is_json_serialisable() -> None:
    """Regression: serialisation must not leak the mapping type into JSON."""
    raw: dict[str, str] = {column.value: "" for column in Column}
    raw[Column.ACCOUNT.value] = "7790"
    entry = JournalEntry(record_ordinal=1, raw=raw)  # all typed fields blank

    result = entry.as_serializable()

    assert type(result["raw"]) is dict
    assert json.loads(json.dumps(result))["amount"] is None


@pytest.mark.unit
def test_frozen_mapping_deepcopy_keeps_immutable_type() -> None:
    """Copies must stay FrozenMapping so models cannot become mutable."""
    original = FrozenMapping({"Betrag": "10,00"})

    copied = copy.deepcopy(original)

    assert type(copied) is FrozenMapping
    with pytest.raises(TypeError):
        copied["Betrag"] = "99,00"  # ty: ignore[invalid-assignment]


@pytest.mark.unit
def test_frozen_mapping_as_plain_dict_yields_mutable_dict() -> None:
    original = FrozenMapping({"Betrag": "10,00"})

    copied = original.as_plain_dict()

    assert type(copied) is dict
    assert copied == {"Betrag": "10,00"}
    copied["Betrag"] = "99,00"
    assert original["Betrag"] == "10,00"
