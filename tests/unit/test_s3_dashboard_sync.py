"""Isolated S3 transport tests; never access actual AWS or the real cache."""
import io
import json
import sys
from datetime import datetime, timezone, timedelta
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import sync_dashboard_gold as sync
from refresh_dashboard_gold import attempt
from dashboard.fixtures.demo_fixtures import generate_demo_gold_datasets


class S3:
    def __init__(self):
        self.time = datetime(2026, 1, 1, tzinfo=timezone.utc)
        self.objects = {}
        self.meta = {}
        for name, frame in generate_demo_gold_datasets().items():
            stream = io.BytesIO()
            pq.write_table(pa.Table.from_pandas(frame), stream)
            self.objects[f"gold/{name}/{name}.parquet"] = stream.getvalue()
            self.meta[name] = {"records_count": len(frame), "file_size_bytes": len(stream.getvalue())}
        self.manifest = {"generation_id": "isolated_test_one", "created_at": self.time.isoformat(),
                         "status": "COMMITTED", "datasets": self.meta}
        self.fail = False
        self.change = False
        self.reads = 0

    def head_object(self, **kwargs):
        return {"LastModified": self.time, "VersionId": "test-version", "ETag": "test-etag"}

    def get_object(self, **kwargs):
        key = kwargs["Key"]
        if key.endswith("latest_generation.json"):
            self.reads += 1
            manifest = {**self.manifest}
            if self.change and self.reads % 2 == 0:
                manifest["generation_id"] = "changed"
            content = json.dumps(manifest).encode()
        else:
            if self.fail:
                raise OSError("isolated transport failure")
            content = self.objects[key]
        return {**self.head_object(), "Body": io.BytesIO(content)}


@pytest.fixture
def source(monkeypatch):
    source = S3()
    monkeypatch.setattr(sync, "get_s3_client", lambda **kwargs: source)
    return source


def test_real_loader_and_repeat_promotion_never_modify_reader_directory(source, tmp_path):
    import dashboard.data.loader as loader
    sync.sync_from_s3(cache_base_dir=str(tmp_path))
    old = json.loads((tmp_path / "current.json").read_text())
    old_path = Path(old["generation_path"])
    original = (old_path / "generation_manifest.json").read_bytes()
    monkey = pytest.MonkeyPatch()
    monkey.setattr(loader, "CURRENT_JSON", tmp_path / "current.json")
    try:
        bundle = loader.load_dashboard_data("live")
        assert bundle.cache_mode == "s3_synced"
        assert bundle.validation_report.datasets_validated == 10
        assert bundle.generation_id == source.manifest["generation_id"]
        sync.sync_from_s3(cache_base_dir=str(tmp_path))
        assert Path(json.loads((tmp_path / "current.json").read_text())["generation_path"]) != old_path
        assert (old_path / "generation_manifest.json").read_bytes() == original
    finally:
        monkey.undo()


@pytest.mark.parametrize("failure", ["download", "manifest", "contract", "size", "newer", "checksum"])
def test_failed_candidate_preserves_last_good_pointer(source, tmp_path, failure, monkeypatch):
    sync.sync_from_s3(cache_base_dir=str(tmp_path))
    pointer = (tmp_path / "current.json").read_bytes()
    source.reads = 0
    if failure == "download":
        source.fail = True
    elif failure == "manifest":
        source.change = True
    elif failure == "size":
        source.meta["gold_skill_demand"]["records_count"] += 1
    elif failure == "checksum":
        source.meta["gold_skill_demand"]["sha256"] = "invalid-checksum"
    elif failure == "contract":
        key = "gold/gold_skill_demand/gold_skill_demand.parquet"
        stream = io.BytesIO()
        pq.write_table(pa.table({"wrong": [1]}), stream)
        source.objects[key] = stream.getvalue()
        source.meta["gold_skill_demand"] = {"records_count": 1, "file_size_bytes": len(stream.getvalue())}
    else:
        original = source.head_object
        monkeypatch.setattr(source, "head_object", lambda **kwargs: {**original(), "LastModified": source.time + timedelta(seconds=2)} if kwargs else original())
    with pytest.raises((ValueError, OSError, RuntimeError)):
        sync.sync_from_s3(cache_base_dir=str(tmp_path))
    assert (tmp_path / "current.json").read_bytes() == pointer


def test_overlap_is_rejected_and_lock_releases(tmp_path):
    with sync.sync_lock(tmp_path):
        with pytest.raises(OSError):
            with sync.sync_lock(tmp_path):
                pytest.fail("overlapping lock acquired")
    with sync.sync_lock(tmp_path):
        pass


def test_refresh_failure_backoff_and_last_success_visibility(tmp_path):
    state, delay = attempt(tmp_path, lambda: {"generation_id": "test-good"}, {}, 300)
    success = state["last_success_at"]
    def fail():
        raise OSError("isolated failure")
    state, delay = attempt(tmp_path, fail, state, 300)
    assert delay == 5 and state["last_success_at"] == success
    assert state["generation_id"] == "test-good" and state["last_error"] == "OSError"
    state, delay = attempt(tmp_path, fail, state, 300)
    assert delay == 10


def test_actual_parquet_pointer_reload_without_service_restart(source, tmp_path, monkeypatch):
    import dashboard.data.loader as loader
    import api.services.data_service as module
    monkeypatch.setattr(loader, "CURRENT_JSON", tmp_path / "current.json")
    monkeypatch.setattr(module, "CURRENT_JSON", tmp_path / "current.json")
    monkeypatch.setattr(module, "LOCAL_GOLD_DIR", tmp_path / "unused")
    sync.sync_from_s3(cache_base_dir=str(tmp_path))
    service = module.DataService(mode="live")
    assert service.get_bundle().generation_id == "isolated_test_one"
    source.manifest["generation_id"] = "isolated_test_two"
    sync.sync_from_s3(cache_base_dir=str(tmp_path))
    service._last_refresh_check = 0
    assert service.get_bundle().generation_id == "isolated_test_two"
    # Malformed replacement pointer must retain the in-memory valid bundle.
    (tmp_path / "current.json").write_text("broken")
    service._last_refresh_check = 0
    assert service.get_bundle().generation_id == "isolated_test_two"


def test_genuine_empty_salary_schema_remains_empty(source, tmp_path):
    frame = generate_demo_gold_datasets()["gold_salary_benchmarks"].iloc[:0]
    stream = io.BytesIO()
    pq.write_table(pa.Table.from_pandas(frame), stream)
    name = "gold_salary_benchmarks"
    source.objects[f"gold/{name}/{name}.parquet"] = stream.getvalue()
    source.meta[name] = {"records_count": 0, "file_size_bytes": len(stream.getvalue())}
    result = sync.sync_from_s3(cache_base_dir=str(tmp_path))
    assert result["files"][name]["rows_count"] == 0


def test_pipeline_empty_marts_publish_real_contracts_without_aws(tmp_path):
    from jobmarket.spark.pipeline import LakehouseETLPipeline
    from dashboard.data.validator import validate_gold_bundle
    pipeline = object.__new__(LakehouseETLPipeline)
    pipeline.gold_dir = tmp_path
    pipeline.storage_mode = "local"
    frames = {}
    for name in sync.EXPECTED_GOLD_DATASETS:
        metadata = pipeline._write_gold_dataset(name, [])
        assert len(metadata["sha256"]) == 64
        frames[name] = pq.read_table(tmp_path / f"{name}.parquet").to_pandas()
        assert frames[name].empty
    assert validate_gold_bundle(frames, {"status":"COMMITTED", "generation_id":"isolated_empty"}).is_valid
