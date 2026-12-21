"""Pluggable Source-B drop backend (local dir or Google Drive)."""

import os

from .base import BASELINE, DATASETS, DropSource
from .local import LocalDropSource

__all__ = ["BASELINE", "DATASETS", "DropSource", "get_drop_source"]


def get_drop_source() -> DropSource:
    """Return the drop backend selected by env DROP_BACKEND (default: local)."""
    backend = os.getenv("DROP_BACKEND", "local").lower()
    if backend == "gdrive":
        from .gdrive import GDriveDropSource
        return GDriveDropSource()
    return LocalDropSource()
