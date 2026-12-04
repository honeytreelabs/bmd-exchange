# BMD Exchange

Python library for importing and exporting BMD NTCS FIBU journal CSV data.

Format specification: [`docs/journal-format.md`](docs/journal-format.md) — the
publishable format contract for the implemented reader/writer. The detailed
internal analysis with evidence status (`BMD_CSV_handoff.md`) is confidential
and kept out of the repository. For the *other* BMD CSV interface (the
Buchungsimport, not implemented here), see
[krautdawg/apaleo-bmd-export — `docs/bmd-format.md`](https://github.com/krautdawg/apaleo-bmd-export/blob/main/docs/bmd-format.md).

## Two different BMD CSV interfaces — what this library covers

BMD's CSV world has (at least) two distinct, incompatible interfaces. This
library currently implements **only the first one**:

| | Journal export (implemented) | Buchungsimport (not implemented) |
|---|---|---|
| Direction | BMD → internal model (read) | internal model → BMD (write) |
| Columns | 23 (`Lfd-Nr;Beleg-Dat;BS;…`) | 17 (`satzart;konto;gkonto;…`) |
| Line endings | LF | CRLF |
| Quoting | mid-field quotes are data | no quoting; `;`, `"`, control characters are sanitized out of texts |
| Semantics | signed `Betrag` with `S`/`H` posting code, tax codes are company-specific | `buchcode` `1`/`2` sign convention, `satzart=0`, `gegenbuchkz=E`, `verbuchkz=A`, 9-digit generated `belegnr` |

The reader rejects the 17-column import schema on purpose: a journal export is
not a Buchungsimport interface (see
[`docs/journal-format.md`](docs/journal-format.md)). Importing into BMD (the
writer side of the import interface) is future work; for that direction see
the apaleo document linked above, which documents the Buchungsimport format
(PR08/PR08A and dvo BuErf dialects, tax-code tables, beleg-number generation,
split-booking hazards) as verified against those sources.

Note that tax-code semantics differ between the two documents and are
evidently company-configuration-specific; they must never be hardcoded.

## Scope

For now this is a library (no CLI) doing strictly A-B conversion:

- `bmd_exchange.model` — data structures representing the journal format
  (`Column`, `JournalEntry`, `Journal`).
- `bmd_exchange.csv_io` — a strict CSV reader and a lossless writer.
- `bmd_exchange.parsing` — strict field parsers (Austrian/German amount and
  date conventions).

The reader intentionally fails on schema deviations (unexpected headers, wrong
row widths, malformed amounts/dates) instead of guessing. The writer re-emits
the original field values verbatim, so read → write round-trips are lossless
on the value level; the byte layout may differ (quoted fields containing the
delimiter are re-quoted per RFC 4180), which the reference export does not do.

## Usage

```python
from bmd_exchange import read_journal, write_journal

journal = read_journal("Poisel 2026 Journal.csv")
print(journal.total_amount())
write_journal(journal, "copy.csv")
```

## Development

Common tasks (see the `Makefile`):

```
make update_deps   # uv lock -U && uv sync
make test          # uv run pytest
make check         # ruff + format check + ty + pytest
```

`tests/test_sample_journal.py` uses `samples/*.csv` as fixture data. Those
files contain real account data and are gitignored — sample-dependent tests
skip automatically when the files are absent.
