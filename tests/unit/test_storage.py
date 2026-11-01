"""Unit tests for LocalStorageBackend."""
import json
import tempfile
from pathlib import Path
from jobmarket.models.job import UnifiedJobPosting
from jobmarket.models.verification import RawPayload
from jobmarket.storage.local import LocalStorageBackend


def test_local_storage_backend():
    with tempfile.TemporaryDirectory() as temp_dir:
        tmp_path = Path(temp_dir)
        storage = LocalStorageBackend(base_dir=tmp_path)

        # 1. Save raw
        payload = RawPayload(
            source="test_source",
            run_id="run-123",
            request_url="https://api.example.com",
            http_status=200,
            data={"items": [{"id": 1, "title": "Dev"}]}
        )
        raw_path = storage.save_raw(payload)
        assert Path(raw_path).exists()
        assert json.loads(Path(raw_path).read_text(encoding="utf-8")) == payload.data

        # 2. Save silver
        job = UnifiedJobPosting(
            source="test_source",
            source_job_id="1",
            company_name="TestCo",
            job_title="Data Engineer"
        )
        silver_path = storage.save_silver([job], source="test_source", run_id="run-123")
        assert Path(silver_path).exists()
        records = json.loads(Path(silver_path).read_text(encoding="utf-8"))
        assert len(records) == 1
        assert records[0]["source_job_id"] == "1"

        # 3. Save report
        rep_path = storage.save_report("summary.md", "# Summary Report")
        assert Path(rep_path).exists()
        assert Path(rep_path).read_text(encoding="utf-8") == "# Summary Report"
