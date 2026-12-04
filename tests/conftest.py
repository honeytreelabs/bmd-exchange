"""Shared fixtures for the bmd-exchange test suite."""

from pathlib import Path

import pytest

SAMPLE_JOURNAL_PATH = Path(__file__).resolve().parent.parent / "samples" / "Poisel 2026 Journal.csv"


@pytest.fixture(scope="session")
def sample_journal_path() -> Path:
    """Locate the real sample journal, skipping tests when it is absent.

    The sample contains real account data and is therefore gitignored; tests
    using it only run where the file is available in-house.

    :returns: path of the sample journal file.
    """
    if not SAMPLE_JOURNAL_PATH.is_file():
        pytest.skip(f"sample journal not available: {SAMPLE_JOURNAL_PATH}")
    return SAMPLE_JOURNAL_PATH
