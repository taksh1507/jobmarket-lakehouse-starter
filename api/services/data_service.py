"""
api/services/data_service.py

In-memory data lifecycle manager for Lakehouse Gold generations.
Ensures generation consistency, atomic reloads, and fallback protection.
"""
import logging
from typing import Optional
from threading import Lock

from api.config import DATA_MODE
from api.exceptions import DatasetNotReadyException
from dashboard.data.loader import DataBundle, load_dashboard_data

logger = logging.getLogger("api.services.data")


class DataService:
    def __init__(self, mode: Optional[str] = None):
        self._mode = (mode or DATA_MODE).lower()
        self._active_bundle: Optional[DataBundle] = None
        self._is_ready: bool = False
        self._lock = Lock()
        self.reload(self._mode)

    @property
    def is_ready(self) -> bool:
        return self._is_ready and self._active_bundle is not None

    @property
    def active_bundle(self) -> Optional[DataBundle]:
        return self._active_bundle

    def get_bundle(self) -> DataBundle:
        """Return active DataBundle or raise HTTP 503 DatasetNotReadyException."""
        if not self._is_ready or self._active_bundle is None:
            raise DatasetNotReadyException(
                "No valid Lakehouse Gold generation is loaded or ready."
            )
        return self._active_bundle

    def reload(self, mode: Optional[str] = None) -> bool:
        """
        Atomically reload and validate Gold generation bundle.
        Preserves the previous active bundle if candidate loading or validation fails.
        """
        target_mode = (mode or self._mode).lower()
        logger.info(f"Initiating atomic bundle reload under mode '{target_mode}'")

        try:
            candidate = load_dashboard_data(mode=target_mode)
            if candidate is None or not candidate.validation_report.is_valid:
                err_msg = "Candidate bundle failed schema validation"
                if candidate and candidate.validation_report.errors:
                    err_msg += f": {candidate.validation_report.errors[0]}"
                logger.error(f"Reload rejected: {err_msg}")
                if self._active_bundle is None:
                    self._is_ready = False
                return False

            with self._lock:
                self._active_bundle = candidate
                self._is_ready = True
                self._mode = target_mode

            logger.info(
                f"Active generation atomically updated to '{candidate.generation_id}' "
                f"(mode: {candidate.cache_mode}, datasets: {len(candidate.datasets)})"
            )
            return True
        except Exception as e:
            logger.error(f"Failed to reload generation bundle: {e}")
            if self._active_bundle is None:
                self._is_ready = False
            return False


# Global singleton instance
data_service = DataService()
