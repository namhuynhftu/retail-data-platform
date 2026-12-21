"""The MinIO client, built in one place from the same env vars everywhere."""
from __future__ import annotations

import os


def minio_client():
    from minio import Minio

    return Minio(
        os.getenv("MINIO_ENDPOINT", "localhost:9000"),
        access_key=os.getenv("MINIO_ROOT_USER", "minioadmin"),
        secret_key=os.getenv("MINIO_ROOT_PASSWORD", "minioadmin"),
        secure=os.getenv("MINIO_SECURE") == "1",
    )
