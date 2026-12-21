"""
Creates required MinIO buckets on first run.
Called by `make up` after MinIO container is healthy.
"""

import os

from minio import Minio

MINIO_ENDPOINT  = os.getenv("MINIO_ENDPOINT", "localhost:9000")
MINIO_ACCESS    = os.getenv("MINIO_ROOT_USER", "minioadmin")
MINIO_SECRET    = os.getenv("MINIO_ROOT_PASSWORD", "minioadmin")

# Lake buckets mirror the warehouse medallion tiers.
# bronze = landed raw parquet; silver/gold reserved for future lake exports;
# dlt-state reserved for dlt pipeline state.
BUCKETS = ["bronze", "silver", "gold", "dlt-state"]

# Buckets that need object versioning switched on explicitly (MinIO's default is off):
# any bucket whose bytes back a published, immutable version. None in this repo today.
VERSIONED: set[str] = set()


def main():
    client = Minio(MINIO_ENDPOINT, access_key=MINIO_ACCESS, secret_key=MINIO_SECRET, secure=False)
    for bucket in BUCKETS:
        if not client.bucket_exists(bucket):
            client.make_bucket(bucket)
            print(f"Created bucket: {bucket}")
        else:
            print(f"Bucket exists: {bucket}")
        if bucket in VERSIONED:
            _ensure_versioning(client, bucket)


def _ensure_versioning(client: Minio, bucket: str) -> None:
    """Idempotent: enabling versioning on an already-versioned bucket is a no-op.

    Called in the same loop pass that creates the bucket, with no write in
    between, because objects written BEFORE versioning is switched on are not
    versioned retroactively. Split these two steps and the first snapshot written
    is the one you cannot recover.
    """
    from minio.versioningconfig import ENABLED, VersioningConfig

    current = client.get_bucket_versioning(bucket).status
    if current == ENABLED:
        print(f"  versioning already enabled: {bucket}")
        return
    client.set_bucket_versioning(bucket, VersioningConfig(ENABLED))
    print(f"  versioning ENABLED: {bucket}")


if __name__ == "__main__":
    main()
