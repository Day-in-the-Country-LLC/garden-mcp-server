"""Cloud storage utilities (GCS signed URLs).

Provides helpers to create short-lived signed URLs for uploading images from
untrusted clients (e.g., mobile apps) and an accompanying signed GET URL that
can be shared with third-party APIs (e.g., Plant.id) for temporary access to
the uploaded image without making the object public.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import timedelta


@dataclass(frozen=True)
class SignedUrlPair:
    """A pair of signed URLs for PUT (upload) and GET (download)."""

    bucket: str
    object_name: str
    upload_url: str
    get_url: str
    content_type: str
    expires_seconds: int


def generate_gcs_signed_upload_url(
    *,
    file_name: str,
    content_type: str,
    expires_seconds: int = 900,
    bucket: str | None = None,
) -> SignedUrlPair:
    """Generate signed PUT and GET URLs for a GCS object.

    Args:
        file_name: Object name within the bucket (e.g., "uploads/img123.jpg").
        content_type: MIME type (e.g., "image/jpeg"). Must match the header used on PUT.
        expires_seconds: Lifetime of the signed URLs.
        bucket: Optional bucket name; if omitted, reads `GARDEN_GCS_BUCKET`.

    Returns:
        SignedUrlPair with both upload (PUT) and read (GET) URLs.
    """

    from google.cloud import storage  # Imported here to ease test monkeypatching

    bucket_name = bucket or os.getenv("GARDEN_GCS_BUCKET")
    if not bucket_name:
        raise RuntimeError("GARDEN_GCS_BUCKET is not set.")

    client = storage.Client()
    bkt = client.bucket(bucket_name)
    blob = bkt.blob(file_name)

    expires = timedelta(seconds=max(60, int(expires_seconds)))
    upload_url = blob.generate_signed_url(
        version="v4",
        expiration=expires,
        method="PUT",
        content_type=content_type,
    )
    get_url = blob.generate_signed_url(
        version="v4",
        expiration=expires,
        method="GET",
    )

    return SignedUrlPair(
        bucket=bucket_name,
        object_name=file_name,
        upload_url=upload_url,
        get_url=get_url,
        content_type=content_type,
        expires_seconds=int(expires_seconds),
    )
