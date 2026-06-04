"""File storage abstraction: Cloudflare R2 with local filesystem fallback.

When R2 env vars are configured, uses boto3 S3-compatible API.
Otherwise falls back to local ./uploads/ directory for development.
"""
import os

UPLOAD_DIR = os.path.abspath("uploads")
os.makedirs(UPLOAD_DIR, exist_ok=True)


def _is_r2_configured() -> bool:
    return all([
        os.getenv("R2_ACCOUNT_ID"),
        os.getenv("R2_ACCESS_KEY_ID"),
        os.getenv("R2_SECRET_ACCESS_KEY"),
        os.getenv("R2_BUCKET_NAME"),
    ])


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
        client.put_object(Bucket=bucket, Key=key, Body=data)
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


def download_file(path_or_key: str) -> bytes | None:
    """Download a file by its storage path/key."""
    if _is_r2_configured():
        client = _get_r2_client()
        bucket = os.getenv("R2_BUCKET_NAME")
        try:
            response = client.get_object(Bucket=bucket, Key=path_or_key)
            return response["Body"].read()
        except Exception:
            return None
    else:
        if not os.path.exists(path_or_key):
            return None
        with open(path_or_key, "rb") as f:
            return f.read()


def delete_file(path_or_key: str):
    """Delete a file by its storage path/key."""
    if _is_r2_configured():
        client = _get_r2_client()
        bucket = os.getenv("R2_BUCKET_NAME")
        try:
            client.delete_object(Bucket=bucket, Key=path_or_key)
        except Exception:
            pass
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
        except Exception:
            return None
    else:
        return None


def file_exists(path_or_key: str) -> bool:
    """Check if a file exists in storage."""
    if _is_r2_configured():
        client = _get_r2_client()
        bucket = os.getenv("R2_BUCKET_NAME")
        try:
            client.head_object(Bucket=bucket, Key=path_or_key)
            return True
        except Exception:
            return False
    else:
        return os.path.exists(path_or_key)
