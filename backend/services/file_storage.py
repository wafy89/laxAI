"""File storage abstraction: Cloudflare R2 with local filesystem fallback.

When R2 env vars are configured, uses boto3 S3-compatible API.
Otherwise falls back to local ./uploads/ directory for development.

In production (R2 configured), all operations raise on failure — never silent.
In development (local), all operations work on the filesystem.
"""
import os
import logging

logger = logging.getLogger(__name__)

UPLOAD_DIR = os.path.abspath("uploads")
os.makedirs(UPLOAD_DIR, exist_ok=True)


class StorageError(Exception):
    """Raised when a storage operation fails in production (R2)."""
    pass


def _is_r2_configured() -> bool:
    return all([
        os.getenv("R2_ACCOUNT_ID"),
        os.getenv("R2_ACCESS_KEY_ID"),
        os.getenv("R2_SECRET_ACCESS_KEY"),
        os.getenv("R2_BUCKET_NAME"),
    ])


def is_r2_configured() -> bool:
    """Public check if R2 storage is configured."""
    return _is_r2_configured()


def _get_r2_client():
    import boto3
    account_id = os.getenv("R2_ACCOUNT_ID")
    return boto3.client(
        service_name="s3",
        endpoint_url=f"https://{account_id}.r2.cloudflarestorage.com",
        aws_access_key_id=os.getenv("R2_ACCESS_KEY_ID"),
        aws_secret_access_key=os.getenv("R2_SECRET_ACCESS_KEY"),
        region_name="auto",
    )


def _r2_key(file_id: str, filename: str) -> str:
    return f"uploads/{file_id}/{filename}"


def upload_file(file_id: str, filename: str, data: bytes) -> str:
    """Upload a file. Returns the storage path/key."""
    if _is_r2_configured():
        client = _get_r2_client()
        bucket = os.getenv("R2_BUCKET_NAME")
        key = _r2_key(file_id, filename)
        try:
            client.put_object(Bucket=bucket, Key=key, Body=data)
        except Exception as e:
            logger.error(f"R2 upload failed for {key}: {e}")
            raise StorageError(f"Failed to upload file to R2: {e}") from e
        return key
    else:
        safe_filename = os.path.basename(filename.replace(" ", "_"))
        file_path = os.path.join(UPLOAD_DIR, safe_filename)
        counter = 1
        name, ext = os.path.splitext(safe_filename)
        while os.path.exists(file_path):
            safe_filename = f"{name}_{counter}{ext}"
            file_path = os.path.join(UPLOAD_DIR, safe_filename)
            counter += 1
        with open(file_path, "wb") as f:
            f.write(data)
        return file_path


def download_file(path_or_key: str) -> bytes:
    """Download a file by its storage path/key. Raises StorageError in production."""
    if _is_r2_configured():
        client = _get_r2_client()
        bucket = os.getenv("R2_BUCKET_NAME")
        try:
            response = client.get_object(Bucket=bucket, Key=path_or_key)
            return response["Body"].read()
        except Exception as e:
            logger.error(f"R2 download failed for {path_or_key}: {e}")
            raise StorageError(f"Failed to download file from R2: {e}") from e
    else:
        if not os.path.exists(path_or_key):
            raise FileNotFoundError(f"File not found: {path_or_key}")
        with open(path_or_key, "rb") as f:
            return f.read()


def delete_file(path_or_key: str):
    """Delete a file by its storage path/key. Raises StorageError in production."""
    if _is_r2_configured():
        client = _get_r2_client()
        bucket = os.getenv("R2_BUCKET_NAME")
        try:
            client.delete_object(Bucket=bucket, Key=path_or_key)
        except Exception as e:
            logger.error(f"R2 delete failed for {path_or_key}: {e}")
            raise StorageError(f"Failed to delete file from R2: {e}") from e
    else:
        if os.path.exists(path_or_key):
            os.remove(path_or_key)


def get_file_url(path_or_key: str) -> str | None:
    """Get a downloadable URL for the file.
    For R2, returns a presigned URL. For local, returns the API path."""
    if _is_r2_configured():
        client = _get_r2_client()
        bucket = os.getenv("R2_BUCKET_NAME")
        try:
            url = client.generate_presigned_url(
                "get_object",
                Params={"Bucket": bucket, "Key": path_or_key},
                ExpiresIn=3600,
            )
            return url
        except Exception as e:
            logger.error(f"R2 presigned URL failed for {path_or_key}: {e}")
            raise StorageError(f"Failed to generate file URL from R2: {e}") from e
    else:
        return None


def file_exists(path_or_key: str) -> bool:
    """Check if a file exists in storage. Raises StorageError in production."""
    if _is_r2_configured():
        client = _get_r2_client()
        bucket = os.getenv("R2_BUCKET_NAME")
        try:
            client.head_object(Bucket=bucket, Key=path_or_key)
            return True
        except Exception as e:
            error_str = str(e).lower()
            if "404" in error_str or "not found" in error_str or "nosuchkey" in error_str:
                return False
            logger.error(f"R2 file_exists check failed for {path_or_key}: {e}")
            raise StorageError(f"Failed to check file in R2: {e}") from e
    else:
        return os.path.exists(path_or_key)
