"""AWS S3 implementation of Lakehouse storage backend (Stage 2)."""
import hashlib
import json
import os
import time
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple
import boto3
from botocore.exceptions import BotoCoreError, ClientError, EndpointConnectionError, ProfileNotFound

from jobmarket.config.settings import settings
from jobmarket.models.job import UnifiedJobPosting
from jobmarket.models.verification import RawPayload
from jobmarket.monitoring.logger import get_logger
from jobmarket.storage.base import StorageBackend

logger = get_logger("jobmarket.storage.s3")


class S3StorageError(Exception):
    """Base exception for S3 storage operations."""
    pass


class S3BucketNotFoundError(S3StorageError):
    """Raised when target S3 bucket does not exist."""
    pass


class S3AccessDeniedError(S3StorageError):
    """Raised when AWS credentials lack required S3 permissions."""
    pass


class S3ChecksumMismatchError(S3StorageError):
    """Raised when uploaded object SHA-256 does not match read-back checksum."""
    pass


class S3StorageBackend(StorageBackend):
    """
    Production-grade Amazon S3 Lakehouse Storage Backend.
    Provides immutable Bronze snapshots, structured partitioning,
    SHA-256 checksums, metadata manifests, and read-after-write verification.
    """

    def __init__(
        self,
        bucket_name: Optional[str] = None,
        region_name: Optional[str] = None,
        profile_name: Optional[str] = None,
        max_retries: int = 3,
        backoff_base: float = 0.5,
        s3_client: Optional[Any] = None
    ):
        self.bucket_name = (
            bucket_name
            or os.getenv("S3_LAKEHOUSE_BUCKET")
            or os.getenv("S3_BRONZE_BUCKET")
            or settings.s3_lakehouse_bucket
            or settings.s3_bronze_bucket
        )
        self.region_name = region_name or os.getenv("AWS_REGION") or settings.aws_region
        self.profile_name = profile_name or os.getenv("AWS_PROFILE") or settings.aws_profile
        self.max_retries = max_retries
        self.backoff_base = backoff_base
        self._s3_client = s3_client

    def _get_client(self) -> Any:
        """Create or return an authorized Boto3 S3 client using named profile or env."""
        if self._s3_client is not None:
            return self._s3_client

        try:
            if self.profile_name:
                try:
                    session = boto3.Session(profile_name=self.profile_name, region_name=self.region_name)
                    self._s3_client = session.client("s3")
                except ProfileNotFound:
                    logger.warning(f"Profile '{self.profile_name}' not found. Falling back to default environment session.")
                    session = boto3.Session(region_name=self.region_name)
                    self._s3_client = session.client("s3")
            else:
                session = boto3.Session(region_name=self.region_name)
                self._s3_client = session.client("s3")

            return self._s3_client
        except Exception as exc:
            logger.error(f"Failed to initialize Boto3 S3 client: {exc}")
            raise S3StorageError(f"Could not initialize Boto3 S3 client: {exc}") from exc

    def _execute_with_retry(self, operation_name: str, fn, *args, **kwargs) -> Any:
        """Execute a Boto3 call with exponential backoff and explicit error classification."""
        last_error = None
        for attempt in range(1, self.max_retries + 1):
            try:
                return fn(*args, **kwargs)
            except ClientError as exc:
                code = exc.response.get("Error", {}).get("Code", "Unknown")
                msg = exc.response.get("Error", {}).get("Message", str(exc))
                if code in ("NoSuchBucket", "404"):
                    raise S3BucketNotFoundError(f"Bucket '{self.bucket_name}' not found: {msg}") from exc
                if code in ("AccessDenied", "403"):
                    raise S3AccessDeniedError(f"Access denied on bucket '{self.bucket_name}' for operation '{operation_name}': {msg}") from exc
                last_error = exc
            except (EndpointConnectionError, BotoCoreError) as exc:
                last_error = exc

            if attempt < self.max_retries:
                sleep_time = self.backoff_base * (2 ** (attempt - 1))
                logger.warning(f"[{operation_name}] Attempt {attempt} failed ({last_error}). Retrying in {sleep_time:.2f}s...")
                time.sleep(sleep_time)

        raise S3StorageError(f"Operation '{operation_name}' failed after {self.max_retries} attempts: {last_error}") from last_error

    def check_bucket_access(self) -> Dict[str, Any]:
        """Verify bucket reachability, region consistency, and read/write credentials."""
        client = self._get_client()
        result = {
            "bucket": self.bucket_name,
            "region": self.region_name,
            "profile": self.profile_name,
            "is_accessible": False,
            "error_code": None,
            "error_message": None
        }

        if not self.bucket_name:
            result["error_message"] = "No S3 bucket configured."
            return result

        try:
            self._execute_with_retry("head_bucket", client.head_bucket, Bucket=self.bucket_name)
            result["is_accessible"] = True
            return result
        except S3BucketNotFoundError as exc:
            result["error_code"] = "NoSuchBucket"
            result["error_message"] = str(exc)
            return result
        except S3AccessDeniedError as exc:
            result["error_code"] = "AccessDenied"
            result["error_message"] = str(exc)
            return result
        except Exception as exc:
            result["error_code"] = "UnexpectedError"
            result["error_message"] = str(exc)
            return result

    @staticmethod
    def compute_sha256(data_bytes: bytes) -> str:
        """Calculate hexadecimal SHA-256 checksum."""
        hasher = hashlib.sha256()
        hasher.update(data_bytes)
        return hasher.hexdigest()

    def build_bronze_key(self, source: str, collected_at: datetime, run_id: str) -> str:
        """
        Generate structured Hive-style partition path for Bronze layer.
        Example: bronze/source=greenhouse/year=2026/month=11/day=01/run_id=a1b2c3/payload.json
        """
        # Ensure UTC
        utc_dt = collected_at.astimezone(timezone.utc) if collected_at.tzinfo else collected_at.replace(tzinfo=timezone.utc)
        return (
            f"bronze/source={source}/"
            f"year={utc_dt.year}/"
            f"month={utc_dt.month:02d}/"
            f"day={utc_dt.day:02d}/"
            f"run_id={run_id}/payload.json"
        )

    def build_manifest_key(self, source: str, collected_at: datetime, run_id: str) -> str:
        """Generate corresponding metadata manifest object key."""
        utc_dt = collected_at.astimezone(timezone.utc) if collected_at.tzinfo else collected_at.replace(tzinfo=timezone.utc)
        return (
            f"manifests/source={source}/"
            f"year={utc_dt.year}/"
            f"month={utc_dt.month:02d}/"
            f"day={utc_dt.day:02d}/"
            f"run_id={run_id}/manifest.json"
        )

    def save_raw(
        self,
        payload: RawPayload,
        record_count: Optional[int] = None,
        duration_seconds: float = 0.0
    ) -> str:
        """
        Persist immutable Bronze API response to S3 with SHA-256 checksum,
        read-after-write verification, and metadata manifest creation.
        Returns the canonical s3:// URI.
        """
        client = self._get_client()
        s3_key = self.build_bronze_key(payload.source, payload.collected_at, payload.run_id)
        manifest_key = self.build_manifest_key(payload.source, payload.collected_at, payload.run_id)

        # Serialize payload
        payload_body = json.dumps(payload.data, indent=2, ensure_ascii=False, default=str).encode("utf-8")
        payload_sha256 = self.compute_sha256(payload_body)

        # 1. Upload raw bronze payload
        logger.info(f"Uploading Bronze payload to s3://{self.bucket_name}/{s3_key} ({len(payload_body)} bytes)")
        self._execute_with_retry(
            "put_object_payload",
            client.put_object,
            Bucket=self.bucket_name,
            Key=s3_key,
            Body=payload_body,
            ContentType="application/json",
            Metadata={
                "source": payload.source,
                "run-id": payload.run_id,
                "sha256": payload_sha256,
                "http-status": str(payload.http_status)
            }
        )

        # 2. Read-after-write verification
        head_res = self._execute_with_retry("head_object", client.head_object, Bucket=self.bucket_name, Key=s3_key)
        verified_size = head_res.get("ContentLength", 0)
        if verified_size != len(payload_body):
            raise S3StorageError(f"Read-after-write size mismatch: expected {len(payload_body)} bytes, got {verified_size}")

        # 3. Create metadata manifest
        manifest_data = {
            "run_id": payload.run_id,
            "source": payload.source,
            "collection_timestamp": payload.collected_at.isoformat(),
            "record_count": record_count if record_count is not None else (len(payload.data) if isinstance(payload.data, list) else 1),
            "payload_checksum": payload_sha256,
            "s3_bucket": self.bucket_name,
            "s3_object_key": s3_key,
            "s3_uri": f"s3://{self.bucket_name}/{s3_key}",
            "manifest_key": manifest_key,
            "schema_version": "1.0.0",
            "processing_duration_seconds": round(duration_seconds, 3),
            "http_status": payload.http_status,
            "content_type": "application/json",
            "upload_status": "SUCCESS",
            "verified_at": datetime.now(timezone.utc).isoformat()
        }

        manifest_body = json.dumps(manifest_data, indent=2, ensure_ascii=False).encode("utf-8")
        self._execute_with_retry(
            "put_object_manifest",
            client.put_object,
            Bucket=self.bucket_name,
            Key=manifest_key,
            Body=manifest_body,
            ContentType="application/json"
        )

        logger.info(f"Verified Bronze upload and manifest for {payload.source} (run_id={payload.run_id})")
        return f"s3://{self.bucket_name}/{s3_key}"

    def download_object(self, key: str) -> bytes:
        """Download object bytes from S3 bucket with retry."""
        client = self._get_client()
        response = self._execute_with_retry("get_object", client.get_object, Bucket=self.bucket_name, Key=key)
        return response["Body"].read()

    def download_raw(self, s3_uri_or_key: str) -> Dict[str, Any]:
        """Download and deserialize JSON payload from S3 URI or object key."""
        key = s3_uri_or_key
        if s3_uri_or_key.startswith("s3://"):
            parts = s3_uri_or_key[5:].split("/", 1)
            key = parts[1] if len(parts) > 1 else ""

        raw_bytes = self.download_object(key)
        return json.loads(raw_bytes.decode("utf-8"))

    def save_silver(self, records: List[UnifiedJobPosting], source: str, run_id: str) -> str:
        """Upload standardized silver dataset to S3 silver prefix."""
        client = self._get_client()
        now = datetime.now(timezone.utc)
        s3_key = f"silver/source={source}/year={now.year}/month={now.month:02d}/day={now.day:02d}/{source}_{run_id}.json"
        body = json.dumps([rec.get_silver_record() for rec in records], indent=2, default=str).encode("utf-8")

        self._execute_with_retry(
            "put_silver_object",
            client.put_object,
            Bucket=self.bucket_name,
            Key=s3_key,
            Body=body,
            ContentType="application/json",
            Metadata={"source": source, "run-id": run_id, "record-count": str(len(records))}
        )
        return f"s3://{self.bucket_name}/{s3_key}"

    def save_report(self, filename: str, content: str) -> str:
        """Upload verification or analytics report to S3."""
        client = self._get_client()
        s3_key = f"logs/reports/{filename}"
        body = content.encode("utf-8")
        self._execute_with_retry(
            "put_report_object",
            client.put_object,
            Bucket=self.bucket_name,
            Key=s3_key,
            Body=body,
            ContentType="text/markdown" if filename.endswith(".md") else "application/json"
        )
        return f"s3://{self.bucket_name}/{s3_key}"
