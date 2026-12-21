"""
DropSource — the pluggable Source-B file backend.

Source B (marketing, inventory, product cost, promotions) is delivered as CSV
files laid out as:

    <root>/<dataset>/baseline.csv          # full history, written at bootstrap
    <root>/<dataset>/date=YYYY-MM-DD.csv   # one per daily tick

The local backend's <root> is `data-sources/google-drive/` (a mirror of the real
Drive folder), so the same files can be hand-uploaded to Google Drive and read by
the gdrive backend unchanged.

Both the generator (writes files) and the lander (reads files) go through this
interface, selected by env DROP_BACKEND=local|gdrive.
"""

from __future__ import annotations

from abc import ABC, abstractmethod

# Source-B datasets and whether they receive daily increments (vs dim/baseline-only).
DATASETS: dict[str, bool] = {
    "campaigns": False,
    "campaign_spends": True,
    "campaign_attribution": True,
    "stores": False,
    "inventory_snapshots": True,
    "store_sales": True,
    "product_costs": False,
    "promotions": False,
}

BASELINE = "baseline.csv"


class DropSource(ABC):
    """Read/write CSV files for the Source-B drop, baseline + daily layout."""

    @abstractmethod
    def write(self, dataset: str, filename: str, header: list[str], rows: list[tuple]) -> None:
        """Create/overwrite a single CSV file for a dataset."""

    @abstractmethod
    def list_files(self, dataset: str) -> list[str]:
        """Return the file names present for a dataset (e.g. baseline.csv, date=...csv)."""

    @abstractmethod
    def read_rows(self, dataset: str, filename: str) -> tuple[list[str], list[dict]]:
        """Return (header, list-of-dict-rows) for one file."""

    @abstractmethod
    def clear(self, dataset: str) -> None:
        """Remove all files for a dataset (used by bootstrap for a clean slate)."""

    # convenience used by the generator
    def write_baseline(self, dataset, header, rows):
        self.write(dataset, BASELINE, header, rows)

    def write_daily(self, dataset, date_str, header, rows):
        self.write(dataset, f"date={date_str}.csv", header, rows)
