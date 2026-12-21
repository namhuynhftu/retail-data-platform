"""
Google Drive backend (real Drive, service account).

Activated by DROP_BACKEND=gdrive. Requires:
  - GOOGLE_APPLICATION_CREDENTIALS = path to a service-account JSON
  - GDRIVE_FOLDER_ID               = parent Drive folder shared with the SA

Layout in Drive mirrors the local one:
  <GDRIVE_FOLDER_ID>/<dataset>/{baseline.csv, date=YYYY-MM-DD.csv}

google-api-python-client + google-auth are imported lazily so the package can be
imported without them when using the local backend.

`fetch_file_bytes` is the same Drive client addressed by file id instead of by
folder, for sources that are a single binary file rather than a CSV dataset
(an uploaded .xlsx). It uses files().get_media(), i.e. alt=media, which is
the only endpoint that works for an .xlsx UPLOADED to Drive (rtpof=true). The
Sheets API and /export?format=xlsx both fail on such a file.
"""

from __future__ import annotations

import csv
import io
import os

from .base import DropSource

_FOLDER_MIME = "application/vnd.google-apps.folder"


def drive_service(creds_path: str | None = None, *, readonly: bool = False):
    """Build the Drive v3 client from the service-account JSON.

    `readonly` narrows the scope: a source that only downloads one file has no
    business holding write access to the Drive.
    """
    creds_path = creds_path or os.getenv("GOOGLE_APPLICATION_CREDENTIALS")
    if not creds_path:
        # A config gap, not a crash: say what is missing and what to do about it.
        raise RuntimeError(
            "GOOGLE_APPLICATION_CREDENTIALS is not set — no service-account JSON "
            "to reach Drive with. Set it, or use a snapshot / the local backend."
        )
    try:
        from google.oauth2 import service_account
        from googleapiclient.discovery import build
    except ImportError as e:  # pragma: no cover
        raise RuntimeError(
            "gdrive backend needs google-api-python-client + google-auth. "
            "Install them or set DROP_BACKEND=local."
        ) from e
    scope = "drive.readonly" if readonly else "drive"
    creds = service_account.Credentials.from_service_account_file(
        creds_path, scopes=[f"https://www.googleapis.com/auth/{scope}"]
    )
    return build("drive", "v3", credentials=creds, cache_discovery=False)


def fetch_file_bytes(file_id: str, creds_path: str | None = None) -> bytes:
    """Download one Drive file verbatim by id. See the module docstring on why
    this must be files().get_media() and not a Sheets export."""
    svc = drive_service(creds_path, readonly=True)
    from googleapiclient.http import MediaIoBaseDownload
    buf = io.BytesIO()
    downloader = MediaIoBaseDownload(buf, svc.files().get_media(fileId=file_id))
    done = False
    while not done:
        _, done = downloader.next_chunk()
    return buf.getvalue()


class GDriveDropSource(DropSource):
    def __init__(self, folder_id: str | None = None, creds_path: str | None = None):
        self.folder_id = folder_id or os.environ["GDRIVE_FOLDER_ID"]
        self._svc = drive_service(creds_path)
        self._dir_cache: dict[str, str] = {}

    # ── folder/file helpers ──────────────────────────────────────────────────
    def _dataset_folder(self, dataset: str) -> str:
        if dataset in self._dir_cache:
            return self._dir_cache[dataset]
        q = (f"'{self.folder_id}' in parents and name='{dataset}' "
             f"and mimeType='{_FOLDER_MIME}' and trashed=false")
        res = self._svc.files().list(q=q, fields="files(id)").execute().get("files", [])
        fid = res[0]["id"] if res else self._svc.files().create(
            body={"name": dataset, "mimeType": _FOLDER_MIME, "parents": [self.folder_id]},
            fields="id",
        ).execute()["id"]
        self._dir_cache[dataset] = fid
        return fid

    def _find_file(self, dataset: str, filename: str) -> str | None:
        folder = self._dataset_folder(dataset)
        q = f"'{folder}' in parents and name='{filename}' and trashed=false"
        res = self._svc.files().list(q=q, fields="files(id)").execute().get("files", [])
        return res[0]["id"] if res else None

    # ── DropSource interface ─────────────────────────────────────────────────
    def write(self, dataset, filename, header, rows):
        from googleapiclient.http import MediaIoBaseUpload
        buf = io.StringIO()
        w = csv.writer(buf)
        w.writerow(header)
        w.writerows(rows)
        media = MediaIoBaseUpload(io.BytesIO(buf.getvalue().encode()), mimetype="text/csv")
        existing = self._find_file(dataset, filename)
        if existing:
            self._svc.files().update(fileId=existing, media_body=media).execute()
        else:
            self._svc.files().create(
                body={"name": filename, "parents": [self._dataset_folder(dataset)]},
                media_body=media, fields="id",
            ).execute()

    def list_files(self, dataset):
        folder = self._dataset_folder(dataset)
        q = f"'{folder}' in parents and trashed=false"
        files, token = [], None
        while True:
            resp = self._svc.files().list(
                q=q, fields="nextPageToken, files(name)", pageToken=token
            ).execute()
            files.extend(f["name"] for f in resp.get("files", []))
            token = resp.get("nextPageToken")
            if not token:
                break
        return sorted(n for n in files if n.endswith(".csv"))

    def read_rows(self, dataset, filename):
        from googleapiclient.http import MediaIoBaseDownload
        fid = self._find_file(dataset, filename)
        if not fid:
            return [], []
        buf = io.BytesIO()
        downloader = MediaIoBaseDownload(buf, self._svc.files().get_media(fileId=fid))
        done = False
        while not done:
            _, done = downloader.next_chunk()
        buf.seek(0)
        reader = csv.DictReader(io.TextIOWrapper(buf, encoding="utf-8-sig"))
        header = reader.fieldnames or []
        return header, list(reader)

    def clear(self, dataset):
        folder = self._dataset_folder(dataset)
        q = f"'{folder}' in parents and trashed=false"
        for f in self._svc.files().list(q=q, fields="files(id)").execute().get("files", []):
            self._svc.files().delete(fileId=f["id"]).execute()
