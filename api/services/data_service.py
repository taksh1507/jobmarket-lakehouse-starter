"""
api/services/data_service.py

In-memory data lifecycle manager for Lakehouse Gold generations.
Ensures generation consistency, atomic reloads, and fallback protection.
"""
import logging
from typing import Optional
from threading import RLock
import time
from dashboard.config import CURRENT_JSON, LOCAL_GOLD_DIR

from api.config import DATA_MODE
from api.exceptions import DatasetNotReadyException
from dashboard.data.loader import DataBundle, load_dashboard_data

logger = logging.getLogger("api.services.data")


class DataService:
    def __init__(self, mode: Optional[str] = None):
        self._mode = (mode or DATA_MODE).lower()
        self._active_bundle: Optional[DataBundle] = None
        self._is_ready: bool = False
        self._lock = RLock()
        self._generation_marker = None
        self._last_refresh_check = 0.0
        self.reload(self._mode)

    def _refresh_if_changed(self):
        with self._lock:
            self._refresh_locked()

    def _refresh_locked(self):
        if self._mode == "demo" or time.monotonic() - self._last_refresh_check < 1:
            return
        self._last_refresh_check = time.monotonic()
        paths = [CURRENT_JSON, LOCAL_GOLD_DIR / "latest_generation.json"]
        marker = tuple((str(path), path.stat().st_mtime_ns if path.exists() else None) for path in paths)
        if marker != self._generation_marker:
            if self.reload(self._mode):
                self._generation_marker = marker

    @property
    def is_ready(self) -> bool:
        self._refresh_if_changed()
        return self._is_ready and self._active_bundle is not None

    @property
    def active_bundle(self) -> Optional[DataBundle]:
        return self._active_bundle

    def get_bundle(self) -> DataBundle:
        """Return active DataBundle or raise HTTP 503 DatasetNotReadyException."""
        self._refresh_if_changed()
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
            if target_mode == "live" and candidate is not None and candidate.cache_mode == "demo":
                logger.warning("Live data is unavailable; refusing synthetic fallback.")
                if self._active_bundle is None or self._active_bundle.cache_mode == "demo":
                    self._is_ready = False
                    self._mode = "live"
                return False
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
