"""Storage provider abstraction supporting Local signed storage, AWS S3, and Cloudflare R2."""
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from pathlib import Path
import shutil
from typing import Any, Optional
from urllib.parse import quote

from app.config import get_settings
from app.security import sign_storage_token

settings = get_settings()

ALLOWED_VIDEO_EXTENSIONS = {".mp4", ".mkv", ".mov", ".webm"}
ALLOWED_CONTENT_TYPES = {
    "video/mp4",
    "video/x-matroska",
    "video/quicktime",
    "video/webm",
    "application/octet-stream",
}


class StorageProvider(ABC):
    @abstractmethod
    def generate_upload_url(
        self,
        object_key: str,
        content_type: str,
        expires_in: Optional[int] = None,
        multipart: bool = False,
    ) -> dict[str, Any]:
        raise NotImplementedError

    @abstractmethod
    def generate_download_url(self, object_key: str, filename: str, expires_in: Optional[int] = None) -> str:
        raise NotImplementedError

    @abstractmethod
    def get_local_path(self, object_key: str, download_to: Optional[Path] = None) -> Path:
        raise NotImplementedError

    @abstractmethod
    def put_local_file(self, local_path: Path, object_key: str, content_type: str = "application/octet-stream") -> int:
        raise NotImplementedError

    @abstractmethod
    def exists(self, object_key: str) -> bool:
        raise NotImplementedError

    @abstractmethod
    def file_size(self, object_key: str) -> int:
        raise NotImplementedError

    @abstractmethod
    def delete(self, object_key: str) -> None:
        raise NotImplementedError


class LocalStorageProvider(StorageProvider):
    """Stores media on local disk with HMAC-signed expiring upload/download URLs."""

    def __init__(self, base_dir: Optional[str] = None):
        self.base_dir = Path(base_dir or settings.local_storage_dir).resolve()
        self.base_dir.mkdir(parents=True, exist_ok=True)

    def _resolve_safe(self, object_key: str) -> Path:
        normalized = object_key.lstrip("/\\").replace("\\", "/")
        target = (self.base_dir / normalized).resolve()
        if not str(target).startswith(str(self.base_dir)):
            raise ValueError("Invalid storage object key (path traversal blocked).")
        return target

    def generate_upload_url(
        self,
        object_key: str,
        content_type: str,
        expires_in: Optional[int] = None,
        multipart: bool = False,
    ) -> dict[str, Any]:
        ttl = expires_in or settings.signed_url_expire_seconds
        expires_at = int(datetime.now(timezone.utc).timestamp()) + ttl
        sig = sign_storage_token(object_key, "upload", expires_at)
        encoded_key = quote(object_key, safe="")
        upload_url = f"/api/storage/local/upload?key={encoded_key}&expires={expires_at}&sig={sig}"
        return {
            "upload_url": upload_url,
            "upload_method": "PUT",
            "multipart": False,
            "upload_id": None,
            "expires_in_seconds": ttl,
            "part_size_bytes": None,
        }

    def generate_download_url(self, object_key: str, filename: str, expires_in: Optional[int] = None) -> str:
        ttl = expires_in or settings.signed_url_expire_seconds
        expires_at = int(datetime.now(timezone.utc).timestamp()) + ttl
        sig = sign_storage_token(object_key, "download", expires_at)
        encoded_key = quote(object_key, safe="")
        encoded_name = quote(filename, safe="")
        return f"/api/storage/local/download?key={encoded_key}&filename={encoded_name}&expires={expires_at}&sig={sig}"

    def get_local_path(self, object_key: str, download_to: Optional[Path] = None) -> Path:
        src = self._resolve_safe(object_key)
        if not src.exists():
            raise FileNotFoundError(f"Object not found in local storage: {object_key}")
        if download_to:
            download_to.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, download_to)
            return download_to
        return src

    def put_local_file(self, local_path: Path, object_key: str, content_type: str = "application/octet-stream") -> int:
        dest = self._resolve_safe(object_key)
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(local_path, dest)
        return dest.stat().st_size

    def write_bytes_stream(self, object_key: str, stream) -> int:
        dest = self._resolve_safe(object_key)
        dest.parent.mkdir(parents=True, exist_ok=True)
        total = 0
        with open(dest, "wb") as f:
            while True:
                chunk = stream.read(1024 * 1024)
                if not chunk:
                    break
                total += len(chunk)
                if total > settings.max_upload_size_bytes:
                    f.close()
                    dest.unlink(missing_ok=True)
                    raise ValueError("Uploaded file exceeds maximum allowed size.")
                f.write(chunk)
        return total

    def exists(self, object_key: str) -> bool:
        return self._resolve_safe(object_key).exists()

    def file_size(self, object_key: str) -> int:
        path = self._resolve_safe(object_key)
        return path.stat().st_size if path.exists() else 0

    def delete(self, object_key: str) -> None:
        path = self._resolve_safe(object_key)
        if path.exists():
            path.unlink()


class S3StorageProvider(StorageProvider):
    """AWS S3 / Cloudflare R2 compatible object storage via boto3."""

    def __init__(self):
        import boto3

        kwargs: dict[str, Any] = {
            "service_name": "s3",
            "region_name": settings.s3_region or "auto",
            "aws_access_key_id": settings.s3_access_key_id,
            "aws_secret_access_key": settings.s3_secret_access_key,
        }
        if settings.s3_endpoint_url:
            kwargs["endpoint_url"] = settings.s3_endpoint_url
        self.client = boto3.client(**kwargs)
        self.bucket = settings.s3_bucket

    def generate_upload_url(
        self,
        object_key: str,
        content_type: str,
        expires_in: Optional[int] = None,
        multipart: bool = False,
    ) -> dict[str, Any]:
        ttl = expires_in or settings.signed_url_expire_seconds
        if multipart:
            resp = self.client.create_multipart_upload(
                Bucket=self.bucket,
                Key=object_key,
                ContentType=content_type,
            )
            upload_id = resp["UploadId"]
            first_part_url = self.client.generate_presigned_url(
                "upload_part",
                Params={
                    "Bucket": self.bucket,
                    "Key": object_key,
                    "UploadId": upload_id,
                    "PartNumber": 1,
                },
                ExpiresIn=ttl,
            )
            return {
                "upload_url": first_part_url,
                "upload_method": "PUT",
                "multipart": True,
                "upload_id": upload_id,
                "expires_in_seconds": ttl,
                "part_size_bytes": 16 * 1024 * 1024,
            }
        url = self.client.generate_presigned_url(
            "put_object",
            Params={
                "Bucket": self.bucket,
                "Key": object_key,
                "ContentType": content_type,
            },
            ExpiresIn=ttl,
        )
        return {
            "upload_url": url,
            "upload_method": "PUT",
            "multipart": False,
            "upload_id": None,
            "expires_in_seconds": ttl,
            "part_size_bytes": None,
        }

    def generate_download_url(self, object_key: str, filename: str, expires_in: Optional[int] = None) -> str:
        ttl = expires_in or settings.signed_url_expire_seconds
        return self.client.generate_presigned_url(
            "get_object",
            Params={
                "Bucket": self.bucket,
                "Key": object_key,
                "ResponseContentDisposition": f'attachment; filename="{filename}"',
            },
            ExpiresIn=ttl,
        )

    def get_local_path(self, object_key: str, download_to: Optional[Path] = None) -> Path:
        if download_to is None:
            raise ValueError("S3StorageProvider.get_local_path requires download_to target path.")
        download_to.parent.mkdir(parents=True, exist_ok=True)
        self.client.download_file(self.bucket, object_key, str(download_to))
        return download_to

    def put_local_file(self, local_path: Path, object_key: str, content_type: str = "application/octet-stream") -> int:
        self.client.upload_file(
            str(local_path),
            self.bucket,
            object_key,
            ExtraArgs={"ContentType": content_type},
        )
        return local_path.stat().st_size

    def exists(self, object_key: str) -> bool:
        try:
            self.client.head_object(Bucket=self.bucket, Key=object_key)
            return True
        except Exception:
            return False

    def file_size(self, object_key: str) -> int:
        resp = self.client.head_object(Bucket=self.bucket, Key=object_key)
        return int(resp.get("ContentLength", 0))

    def delete(self, object_key: str) -> None:
        self.client.delete_object(Bucket=self.bucket, Key=object_key)


_storage_instance: Optional[StorageProvider] = None


def get_storage() -> StorageProvider:
    global _storage_instance
    if _storage_instance is None:
        if settings.storage_backend in {"s3", "r2"}:
            _storage_instance = S3StorageProvider()
        else:
            _storage_instance = LocalStorageProvider()
    return _storage_instance
