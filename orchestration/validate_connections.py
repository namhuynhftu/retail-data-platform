"""
Step 1 of the pipeline: validate connectivity to MySQL, MinIO and the Source-B
drop backend. Exits non-zero (failing the Airflow task) if anything is unreachable.
"""

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ingestion"))  # for `drop`


def main() -> None:
    from sqlalchemy import create_engine, text
    from minio import Minio

    url = (
        f"mysql+mysqlconnector://{os.getenv('MYSQL_USER', 'admin')}:"
        f"{os.getenv('MYSQL_PASSWORD', 'admin')}@"
        f"{os.getenv('MYSQL_HOST', 'localhost')}:"
        f"{os.getenv('MYSQL_PORT', '3306')}/"
        f"{os.getenv('MYSQL_DATABASE', 'retail')}"
    )
    with create_engine(url).connect() as conn:
        conn.execute(text("SELECT 1"))
    print("MySQL connection OK")

    bucket = os.getenv("BRONZE_BUCKET", "bronze")
    client = Minio(
        os.getenv("MINIO_ENDPOINT", "localhost:9000"),
        access_key=os.getenv("MINIO_ROOT_USER", "minioadmin"),
        secret_key=os.getenv("MINIO_ROOT_PASSWORD", "minioadmin"),
        secure=False,
    )
    if not client.bucket_exists(bucket):
        raise SystemExit(f"MinIO bucket '{bucket}' does not exist")
    print("MinIO connection OK")

    backend = os.getenv("DROP_BACKEND", "local").lower()
    if backend == "gdrive":
        from drop import get_drop_source
        get_drop_source().list_files("campaigns")  # forces service-account auth
        print("Drop (gdrive) connection OK")
    else:
        print("Drop (local) backend — file-based, no remote check")
    print("All connections validated.")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:  # noqa: BLE001
        print(f"Connection validation FAILED: {exc}", file=sys.stderr)
        sys.exit(1)
