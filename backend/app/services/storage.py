import shutil
import uuid
from pathlib import Path

from app.core.config import settings


class LocalStorage:
    def __init__(self) -> None:
        self.root = Path(settings.STORAGE_DIR)
        self.root.mkdir(parents=True, exist_ok=True)

    def save(self, key: str, data: bytes) -> str:
        target = self.root / key
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        return key

    def load(self, key: str) -> bytes:
        return (self.root / key).read_bytes()

    def delete(self, key: str) -> None:
        target = self.root / key
        if target.is_file():
            target.unlink()
        elif target.is_dir():
            shutil.rmtree(target)


class MinioStorage:
    def __init__(self) -> None:
        from minio import Minio

        self.client = Minio(
            settings.MINIO_ENDPOINT,
            access_key=settings.MINIO_ACCESS_KEY,
            secret_key=settings.MINIO_SECRET_KEY,
            secure=settings.MINIO_SECURE,
        )
        if not self.client.bucket_exists(settings.MINIO_BUCKET):
            self.client.make_bucket(settings.MINIO_BUCKET)

    def save(self, key: str, data: bytes) -> str:
        import io

        self.client.put_object(
            settings.MINIO_BUCKET, key, io.BytesIO(data), len(data)
        )
        return key

    def load(self, key: str) -> bytes:
        response = self.client.get_object(settings.MINIO_BUCKET, key)
        try:
            return response.read()
        finally:
            response.close()
            response.release_conn()

    def delete(self, key: str) -> None:
        self.client.remove_object(settings.MINIO_BUCKET, key)


def get_storage():
    if settings.STORAGE_BACKEND.lower() == "minio":
        return MinioStorage()
    return LocalStorage()


def make_object_key(base_id: int, filename: str) -> str:
    suffix = Path(filename).suffix.lower()
    return f"bases/{base_id}/{uuid.uuid4().hex}{suffix}"
