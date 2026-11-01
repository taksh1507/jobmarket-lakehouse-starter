"""Storage package."""
from jobmarket.storage.base import StorageBackend
from jobmarket.storage.local import LocalStorageBackend
from jobmarket.storage.s3 import S3StorageBackend

__all__ = ["StorageBackend", "LocalStorageBackend", "S3StorageBackend"]

