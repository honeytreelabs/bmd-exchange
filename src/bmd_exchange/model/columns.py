"""Canonical journal columns in BMD export order."""

from enum import StrEnum


class Column(StrEnum):
    """The 23 journal columns of a BMD NTCS FIBU journal export.

    Member order mirrors the canonical column order of the export header
    (see ``BMD_CSV_handoff.md``, section 2). Field semantics are documented
    there as well; most fields are kept verbatim as strings, only
    ``Beleg-Dat`` and ``Betrag`` are parsed into typed values.
    """

    #: Laufende Nummer (per-leg sequence, not a transaction group key)
    SEQUENCE_NUMBER = "Lfd-Nr"
    #: Belegdatum (document date, ``DD.MM.YYYY``)
    DOCUMENT_DATE = "Beleg-Dat"
    #: Buchungssymbol (booking symbol, e.g. ``SP``, ``BU``, ``EB``)
    BOOKING_SYMBOL = "BS"
    #: Belegnummer (document number, mixed formats - preserve as string)
    DOCUMENT_NUMBER = "Beleg-Nr"
    #: Kontonummer (account number)
    ACCOUNT = "Kto-Nr"
    #: Gegenkontonummer (counter-account number)
    COUNTER_ACCOUNT = "GKto-Nr"
    #: Buchungscode (posting code, ``S``/``H`` in the reference export)
    POSTING_CODE = "BC"
    #: Waehrung (currency)
    CURRENCY = "WAE"
    #: Betrag (signed amount, Austrian decimal conventions)
    AMOUNT = "Betrag"
    #: Steuercode (tax code)
    TAX_CODE = "StC"
    #: Steuersymbol (tax symbol, unconfirmed semantics - preserve verbatim)
    TAX_SYMBOL = "Sy"
    #: Steuerprozentsatz (tax percentage; blank and ``0`` are distinct)
    TAX_PERCENT = "Proz"
    #: Steuerbetrag (tax amount associated with the account side)
    TAX_AMOUNT = "Steuer"
    #: Steuerinformation (candidate: tax amount of the counter-account side)
    TAX_INFO = "Steuerinfo"
    #: Skonto (early-payment discount)
    DISCOUNT = "Skonto"
    #: Buchungstext (posting text; preserve Unicode, quotes and line breaks)
    TEXT = "Text"
    #: Kostenstelle (cost centre)
    COST_CENTRE = "Kostenstelle"
    #: Offener Posten (open-item indicator, encoding unknown)
    OPEN_ITEM = "OP"
    #: Externe Belegnummer (external document reference)
    EXTERNAL_DOCUMENT_NUMBER = "Ext. Beleg-Nr"
    #: Buchungsperiode (accounting period; not derivable from the date alone)
    PERIOD = "Periode"
    #: Dokument (document reference; do not assume a path)
    DOCUMENT = "Dokument"
    #: Notiz (additional notes)
    NOTE = "Notiz"
    #: Unknown column - do not infer meaning or discard
    UNKNOWN = "AD"
