"""Import and export of BMD NTCS FIBU journal CSV data.

This is a library, not a CLI (yet). It parses BMD journal exports into
typed, lossless data structures (strictly A-B for now) and writes them back
out byte-faithfully where possible. See ``BMD_CSV_handoff.md`` for the
format specification and its evidence status.
"""

from bmd_exchange.csv_io import read_journal, render_journal, write_journal
from bmd_exchange.model import Column, Journal, JournalEntry

__all__ = ["Column", "Journal", "JournalEntry", "read_journal", "render_journal", "write_journal"]
