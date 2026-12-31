"""Uploaded files: an S3-compatible bucket in production, a folder on your computer locally."""

import asyncio
from functools import lru_cache
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError

from app.config import get_settings
from app.errors import FileRejected, ServiceUnavailable

FILE_SIGNATURES = {
    "image/jpeg": (b"\xff\xd8\xff", ".jpg"),
    "image/png": (b"\x89PNG\r\n\x1a\n", ".png"),
    "application/pdf": (b"%PDF-", ".pdf"),
}
EXTENSIONS = {kind: extension for kind, (_, extension) in FILE_SIGNATURES.items()} | {
    "text/csv": ".csv"
}
IMAGE_TYPES = {"image/jpeg", "image/png"}


def max_upload_bytes() -> int:
    return get_settings().max_upload_mb * 1024 * 1024


def detect_content_type(content: bytes, allowed: set[str]) -> str:
    """Trust the first bytes of the file, not the name or type the browser sent."""
    if not content:
        raise FileRejected("That file is empty.")
    if len(content) > max_upload_bytes():
        raise FileRejected(f"That file is too big. The limit is {get_settings().max_upload_mb} MB.")
    for content_type, (signature, _) in FILE_SIGNATURES.items():
        if content_type in allowed and content.startswith(signature):
            return content_type
    kinds = "a JPG or PNG photo" + (" or a PDF" if "application/pdf" in allowed else "")
    raise FileRejected(f"Please choose {kinds}.")


@lru_cache
def get_s3_client() -> Any:
    settings = get_settings()
    access_key = settings.storage_access_key_id
    secret_key = settings.storage_secret_access_key
    return boto3.client(
        "s3",
        endpoint_url=settings.storage_endpoint_url,
        aws_access_key_id=access_key.get_secret_value() if access_key else None,
        aws_secret_access_key=secret_key.get_secret_value() if secret_key else None,
        region_name="auto",
        config=Config(
            connect_timeout=5,
            read_timeout=20,
            retries={"max_attempts": 3, "mode": "standard"},
            # Not every S3-compatible store accepts the newer checksums boto3 adds by default.
            request_checksum_calculation="when_required",
            response_checksum_validation="when_required",
        ),
    )


def local_path(file_key: str) -> Path:
    return Path(get_settings().local_storage_dir) / file_key


def write_local_file(file_key: str, content: bytes) -> None:
    path = local_path(file_key)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)


async def save_file(folder: str, owner_id: UUID, content: bytes, content_type: str) -> str:
    """Store the file and return its key. Only the key goes in the database."""
    file_key = f"{folder}/{owner_id}/{uuid4().hex}{EXTENSIONS[content_type]}"
    bucket = get_settings().storage_bucket
    try:
        if bucket:
            await asyncio.to_thread(
                get_s3_client().put_object,
                Bucket=bucket,
                Key=file_key,
                Body=content,
                ContentType=content_type,
            )
        else:
            await asyncio.to_thread(write_local_file, file_key, content)
    except (BotoCoreError, ClientError, OSError) as error:
        raise ServiceUnavailable("We could not save the file. Please try again.") from error
    return file_key


async def load_file(file_key: str) -> bytes:
    bucket = get_settings().storage_bucket
    try:
        if not bucket:
            return await asyncio.to_thread(local_path(file_key).read_bytes)
        response = await asyncio.to_thread(get_s3_client().get_object, Bucket=bucket, Key=file_key)
        return await asyncio.to_thread(response["Body"].read)
    except (BotoCoreError, ClientError, OSError) as error:
        raise ServiceUnavailable("We could not open the file. Please try again.") from error
