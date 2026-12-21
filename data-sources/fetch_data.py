"""
Fetch the demo dataset from the shared Google Drive folder into the repo, so the
pipeline runs on a fresh machine without regenerating.

Downloads the public Drive folder (which contains `raw/` + `google-drive/`) and
places its contents into:
  data-sources/raw/            -> seeds MySQL (loader.py)
  data-sources/google-drive/   -> Source-B drop (local backend)

gdown is used to LIST the folder, but its per-file download path regularly fails
on public files with `FileURLRetrievalError: Cannot retrieve the public link`
(the confirmation-page flow breaks under load). So each file is fetched over
plain HTTP first, with gdown as the fallback.

Override the source with env OMEGA_DATA_GDRIVE_URL. Runs inside the Airflow
container (has gdown) via `make fetch-data`, but also works on any host with gdown.

If the Drive folder is unreachable entirely, use `make bootstrap` instead — it
generates an equivalent dataset from scratch with no external dependency.
"""

from __future__ import annotations

import os
import shutil
import sys
import urllib.error
import urllib.request
from pathlib import Path

import gdown

URL = os.getenv(
    "OMEGA_DATA_GDRIVE_URL",
    "https://drive.google.com/drive/folders/1xpQfTCtHKHUo1R6yhro--d7rcP7f5QVV",
)
ROOT = Path(__file__).resolve().parents[1]            # repo root
DATA = ROOT / "data-sources"
TMP = DATA / ".gdrive_download"
UA = "Mozilla/5.0 (compatible; retail-data-platform/1.0)"


def _http_download(file_id: str, dest: Path) -> bool:
    """Fetch a public Drive file over plain HTTP. False if Drive served HTML instead."""
    url = f"https://drive.google.com/uc?export=download&id={file_id}"
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            head = resp.read(512)
            # An interstitial/consent page means the plain path did not work.
            if head[:1] == b"<" or b"<html" in head[:512].lower():
                return False
            dest.parent.mkdir(parents=True, exist_ok=True)
            with open(dest, "wb") as fh:
                fh.write(head)
                shutil.copyfileobj(resp, fh)
    except (urllib.error.URLError, TimeoutError, OSError):
        return False
    return dest.exists() and dest.stat().st_size > 0


def _gdown_download(file_id: str, dest: Path) -> bool:
    try:
        dest.parent.mkdir(parents=True, exist_ok=True)
        gdown.download(id=file_id, output=str(dest), quiet=True)
    except Exception:  # noqa: BLE001 — any download failure means 'not fetched'
        return False
    return dest.exists() and dest.stat().st_size > 0


def _download_folder(dest_root: Path) -> None:
    """List the Drive folder with gdown, then fetch each file (HTTP, gdown fallback)."""
    entries = gdown.download_folder(url=URL, output=str(dest_root), quiet=True, skip_download=True)
    if not entries:
        sys.exit(f"ERROR: could not list the Drive folder {URL}\n"
                 "       Use `make bootstrap` to generate the dataset instead.")

    ok, failed = 0, []
    for entry in entries:
        target = Path(entry.local_path)
        if target.name == ".DS_Store":
            continue
        if _http_download(entry.id, target) or _gdown_download(entry.id, target):
            ok += 1
        else:
            failed.append(target.name)
    print(f"  downloaded {ok} file(s)" + (f", {len(failed)} failed: {', '.join(failed)}" if failed else ""))
    if failed:
        sys.exit("ERROR: some files could not be downloaded from Drive.\n"
                 "       Use `make bootstrap` to generate the dataset instead.")


def _find_dir(base: Path, name: str) -> Path | None:
    for p in base.rglob(name):
        if p.is_dir():
            return p
    return None


def _place(src: Path, dest: Path) -> int:
    dest.mkdir(parents=True, exist_ok=True)
    n = 0
    for item in src.iterdir():
        if item.name == ".DS_Store":
            continue
        target = dest / item.name
        if target.exists():
            shutil.rmtree(target) if target.is_dir() else target.unlink()
        shutil.move(str(item), str(target))
        n += 1
    return n


def main() -> None:
    shutil.rmtree(TMP, ignore_errors=True)
    TMP.mkdir(parents=True)
    print(f"Downloading dataset from {URL} ...")
    _download_folder(TMP)

    placed = False
    for sub, dest in [("raw", DATA / "raw"), ("google-drive", DATA / "google-drive")]:
        src = _find_dir(TMP, sub)
        if not src:
            print(f"  WARN: '{sub}' not found in the downloaded folder")
            continue
        n = _place(src, dest)
        print(f"  placed {n} item(s) -> {dest.relative_to(ROOT)}")
        placed = True

    shutil.rmtree(TMP, ignore_errors=True)
    if not placed:
        print("ERROR: neither raw/ nor google-drive/ found in the Drive folder", file=sys.stderr)
        sys.exit(1)
    print("Done. Run `make load` then `make ingest` / `make transform` (or `make all`).")


if __name__ == "__main__":
    main()
