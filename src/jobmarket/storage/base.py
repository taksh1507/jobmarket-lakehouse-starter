"""Storage backend abstraction for Lakehouse layers."""
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional
from jobmarket.models.verification import RawPayload
from jobmarket.models.job import UnifiedJobPosting


class StorageBackend(ABC):
    """Abstract interface for storing raw, silver, and gold datasets."""

    @abstractmethod
    def save_raw(
        self,
        payload: RawPayload,
        record_count: Optional[int] = None,
        duration_seconds: float = 0.0
    ) -> str:
        """Persist immutable bronze raw API payload."""
        pass

    @abstractmethod
    def save_silver(self, records: List[UnifiedJobPosting], source: str, run_id: str) -> str:
        """Persist standardized silver records."""
        pass

    @abstractmethod
    def save_report(self, filename: str, content: str) -> str:
        """Persist verification or data quality report."""
        pass

