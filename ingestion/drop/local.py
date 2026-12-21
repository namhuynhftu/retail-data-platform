"""Local drop backend — reads/writes data-sources/google-drive/ (mirrors Drive)."""

from __future__ import annotations

import csv
import os
from pathlib import Path

from .base import DropSource

# ingestion/drop/local.py -> parents[2] == repo root
_REPO_ROOT = Path(__file__).resolve().parents[2]
_DEFAULT_ROOT = _REPO_ROOT / "data-sources" / "google-drive"


class LocalDropSource(DropSource):
    def __init__(self, root: Path | str | None = None):
        self.root = Path(root or os.getenv("DROP_LOCAL_ROOT") or _DEFAULT_ROOT)

    def _dir(self, dataset: str) -> Path:
        d = self.root / dataset
        d.mkdir(parents=True, exist_ok=True)
        return d

    def write(self, dataset, filename, header, rows):
        path = self._dir(dataset) / filename
        with open(path, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(header)
            w.writerows(rows)

    def list_files(self, dataset):
        d = self.root / dataset
        if not d.exists():
            return []
        return sorted(p.name for p in d.iterdir() if p.suffix == ".csv")

    def read_rows(self, dataset, filename):
        path = self.root / dataset / filename
        with open(path, newline="", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            header = reader.fieldnames or []
            rows = list(reader)
        return header, rows

    def clear(self, dataset):
        d = self.root / dataset
        if d.exists():
            for p in d.glob("*.csv"):
                p.unlink()
