import asyncio
from urllib.parse import quote

import boto3
from botocore.config import Config
from tracker.shared.core.config import settings

s3 = boto3.client(
    "s3",
    endpoint_url=settings.AWS_ENDPOINT_URL_S3,
    aws_access_key_id=settings.AWS_ACCESS_KEY_ID,
    aws_secret_access_key=settings.AWS_SECRET_ACCESS_KEY,
    region_name=settings.AWS_REGION,
    # Neon rejects presigned URLs signed with boto3's default SigV2
    config=Config(signature_version="s3v4", s3={"addressing_style": "path"}),
)


async def upload_file(key: str, body: bytes, content_type: str) -> None:
    await asyncio.to_thread(
        s3.put_object, Bucket=settings.S3_BUCKET, Key=key, Body=body, ContentType=content_type
    )


async def delete_file(key: str) -> None:
    await asyncio.to_thread(s3.delete_object, Bucket=settings.S3_BUCKET, Key=key)


def get_file_url(key: str, filename: str | None = None, expires_in: int = 3600) -> str:
    params = {"Bucket": settings.S3_BUCKET, "Key": key}
    if filename:
        # RFC 5987 form: safe for accents and for quotes in user-chosen names
        params["ResponseContentDisposition"] = f"attachment; filename*=UTF-8''{quote(filename)}"
    return s3.generate_presigned_url("get_object", Params=params, ExpiresIn=expires_in)


def _list_objects(prefix: str) -> list[dict]:
    paginator = s3.get_paginator("list_objects_v2")
    pages = paginator.paginate(Bucket=settings.S3_BUCKET, Prefix=prefix)
    return [obj for page in pages for obj in page.get("Contents", [])]


async def list_files(prefix: str = "") -> list[dict]:
    """Bucket objects under `prefix`, as boto3 returns them (`Key`, `LastModified`, ...)."""
    return await asyncio.to_thread(_list_objects, prefix)


async def delete_files_with_prefix(prefix: str) -> None:
    if not prefix:
        raise ValueError("An empty prefix would delete the whole bucket")
    # One call per key instead of delete_objects: a user has a handful of CVs and not every
    # S3-compatible store supports the batch call
    for obj in await list_files(prefix):
        await delete_file(obj["Key"])
