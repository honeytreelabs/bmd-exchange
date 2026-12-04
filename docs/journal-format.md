# BMD NTCS FIBU journal export format

This is the publishable format contract for `bmd_exchange.csv_io`. It
describes the **Buchungsjournal export** (reading direction) that the library
implements. It deliberately does *not* describe the BMD Buchungsimport
interface, which has a different schema — see the README.

Field *semantics* (tax logic, posting-code domain, counter-account handling)
are company-configuration-specific and out of scope here; this document pins
down only what the parser enforces. The internal, more detailed analysis with
evidence status is kept in `BMD_CSV_handoff.md`, which is confidential and not
part of the repository.

## File properties

| Property | Value | Parser behaviour |
|---|---|---|
| Encoding | Windows-1252 (no BOM) or UTF-8 with/without BOM | Detected: BOM → `utf-8-sig`; otherwise candidates tried strictly in order (`utf-8`, then `cp1252`) |
| Delimiter | Semicolon (`;`) | Configurable; validated against the header |
| Line endings | LF (no CRLF) | Accepted as-is |
| Trailing separator | Every line (header included) ends with one additional delimiter, i.e. an unnamed empty 24th field | Tolerated: exactly one trailing empty field is stripped; any other width mismatch is rejected |
| Quoting | Double quotes may appear *inside* fields as data, unquoted | Parsed with a real CSV parser (`strict=True`); no string splitting |
| Blank vs. zero | Blank fields are distinct from `0` values | Preserved; parsed numeric accessors return `None` for blank |

## Header

Exactly 23 columns, in this order (optionally followed by the trailing
separator):

```
Lfd-Nr;Beleg-Dat;BS;Beleg-Nr;Kto-Nr;GKto-Nr;BC;WAE;Betrag;StC;Sy;Proz;Steuer;Steuerinfo;Skonto;Text;Kostenstelle;OP;Ext. Beleg-Nr;Periode;Dokument;Notiz;AD
```

| Column | Interpretation | Handling |
|---|---|---|
| `Lfd-Nr` | Per-leg sequence number (not a transaction group key) | string |
| `Beleg-Dat` | Document date, `DD.MM.YYYY` | parsed to `datetime.date`, `None` if blank |
| `BS` | Booking symbol (e.g. `SP`, `BU`, `EB`; company-specific) | string |
| `Beleg-Nr` | Document number, mixed formats (zero-padded, unpadded, alphanumeric) | string — never cast to int, leading zeros preserved |
| `Kto-Nr` | Account number | string |
| `GKto-Nr` | Counter-account number | string |
| `BC` | Posting code (`S`/`H` in the reference export) | string |
| `WAE` | Currency | string |
| `Betrag` | Signed amount | parsed to `Decimal`, `None` if blank |
| `StC` | Tax code (company-specific) | string |
| `Sy` | Tax symbol (semantics unconfirmed) | string, preserved verbatim |
| `Proz` | Tax percentage; blank and `0` both occur and are distinct | parsed to `Decimal`, `None` if blank |
| `Steuer` | Tax amount associated with the account side | parsed to `Decimal`, `None` if blank |
| `Steuerinfo` | Unconfirmed | string, preserved verbatim |
| `Skonto` | Early-payment discount | parsed to `Decimal`, `None` if blank |
| `Text` | Posting text (Unicode, quotes, no embedded newlines observed) | string, preserved verbatim |
| `Kostenstelle` | Cost centre | string |
| `OP` | Open-item indicator (encoding unknown) | string |
| `Ext. Beleg-Nr` | External document reference | string |
| `Periode` | Accounting period (not derivable from the date alone) | string |
| `Dokument` | Document reference (not assumed to be a path) | string |
| `Notiz` | Notes | string |
| `AD` | Unknown | string, never discarded or interpreted |

## Field formats

**Dates** (`Beleg-Dat`): strictly `DD.MM.YYYY` with zero-padded day and month;
anything else (including ISO dates and unpadded components) is rejected.

**Amounts** (`Betrag`, `Proz`, `Steuer`, `Skonto`):

- Decimal separator: comma (`23,20`).
- Thousands separator: period, only in groups of three (`1.200,00`); ambiguous
  groupings such as `12.34` are rejected.
- Sign: leading (`-1200,56` or `+1200,56`) or trailing minus (`1200,56-`), but
  never both; conflicting signs (e.g. `+123,45-`) are rejected.
- Blank means "no value", distinct from `0,00`.
- Values are parsed exactly (`decimal.Decimal`), independent of the decimal
  context's precision.

## Error handling

The reader is strict by design and fails on schema deviations instead of
guessing. All errors derive from `bmd_exchange.exceptions.JournalFormatError`:

- `JournalHeaderError` — empty file, unexpected header (names, order, width),
  or malformed CSV in the header.
- `JournalRowError` — wrong row width, blank line, malformed CSV, or an
  unparsable date/amount; carries the 1-based `ordinal` of the offending row.
- `JournalFormatError` — the file cannot be decoded with any candidate
  encoding.

## Synthetic example

```text
Lfd-Nr;Beleg-Dat;BS;Beleg-Nr;Kto-Nr;GKto-Nr;BC;WAE;Betrag;StC;Sy;Proz;Steuer;Steuerinfo;Skonto;Text;Kostenstelle;OP;Ext. Beleg-Nr;Periode;Dokument;Notiz;AD;
1;15.01.2026;BK;42;7790;2800;S;EUR;23,20;;;;;;;Bankgebuehren;;;;1;;;;
2;15.01.2026;BK;42;2800;7790;H;EUR;-23,20;;;;;;;Bankgebuehren;;;;1;;;;
```

(The example is synthetic; it does not correspond to a real export.)
