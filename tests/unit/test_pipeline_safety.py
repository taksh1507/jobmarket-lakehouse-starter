"""
Regression tests for two pipeline safety guarantees:

1. A failed read of existing Silver history aborts the run before any write.
2. Gold is published only after the data quality gate passes.
"""
from datetime import datetime, timezone

import pytest

from jobmarket.adapters.registry import registry
from jobmarket.models.verification import RawPayload
from jobmarket.orchestration.models import PipelineRunConfig
from jobmarket.orchestration.pipeline_orchestrator import PipelineOrchestrator
from jobmarket.spark.pipeline import LakehouseETLPipeline

BATCH = {"remotive": [{"jobs": [{"id": 1, "title": "Python Data Engineer", "company_name": "Acme",
                                "description": "Build and operate data pipelines in Python.",
                                "url": "https://example.test/1"}]}]}


class FakeTable:
    def __init__(self, writes, fail_on):
        self.writes, self.fail_on = writes, fail_on

    def scan(self):
        if self.fail_on == "scan":
            raise RuntimeError("transient read error")
        raise AssertionError("unexpected scan")

    def overwrite(self, table):
        self.writes.append("overwrite")

    def append(self, table):
        self.writes.append("append")


class FakeCatalog:
    def __init__(self, fail_on):
        self.writes, self.fail_on = [], fail_on

    def table_exists(self, ident):
        if self.fail_on == "table_exists":
            raise RuntimeError("transient Glue error")
        return True

    def load_table(self, ident):
        if self.fail_on == "load_table":
            raise RuntimeError("transient metadata error")
        return FakeTable(self.writes, self.fail_on)


def s3_pipeline(tmp_path):
    return LakehouseETLPipeline(
        s3_bucket="test-bucket", aws_profile=None, local_base_dir=str(tmp_path),
        storage_mode="s3", sync_catalog=True,
    )


@pytest.mark.parametrize("fail_on", ["table_exists", "load_table", "scan"])
def test_unreadable_glue_history_aborts_before_any_write(tmp_path, fail_on):
    pipeline = s3_pipeline(tmp_path)
    catalog = FakeCatalog(fail_on)
    pipeline._glue_catalog = catalog

    with pytest.raises(RuntimeError, match="transient"):
        pipeline.run_pipeline(source_data=BATCH)

    assert catalog.writes == []
    assert not list(tmp_path.rglob("*.parquet"))


def test_table_missing_from_glue_is_still_a_clean_bootstrap(tmp_path):
    pipeline = s3_pipeline(tmp_path)

    class EmptyCatalog:
        def table_exists(self, ident):
            return False

    pipeline._glue_catalog = EmptyCatalog()

    assert pipeline._load_existing_records("silver_job_postings") == []


def test_corrupt_local_history_is_not_replaced(tmp_path):
    data_dir = tmp_path / "silver" / "iceberg" / "silver_job_postings" / "data"
    data_dir.mkdir(parents=True)
    corrupt = data_dir / "silver_job_postings_snap_1.parquet"
    corrupt.write_bytes(b"not parquet")
    pipeline = LakehouseETLPipeline(local_base_dir=str(tmp_path), aws_profile=None)

    with pytest.raises(Exception):
        pipeline.run_pipeline(source_data=BATCH)

    assert corrupt.read_bytes() == b"not parquet"


async def run_orchestrator(tmp_path, monkeypatch, run_id, threshold):
    async def fetch_raw(client, board_slug=None):
        return RawPayload(
            source="remotive", run_id=run_id, request_url="https://example.test",
            http_status=200, collected_at=datetime.now(timezone.utc),
            data=BATCH["remotive"][0],
        )

    monkeypatch.setattr(registry.get("remotive"), "fetch_raw", fetch_raw)
    publications = []
    publish = LakehouseETLPipeline._publish_all_gold_datasets

    def record_publish(self, datasets, generation_id=None):
        publications.append(run_id)
        return publish(self, datasets, generation_id)

    monkeypatch.setattr(LakehouseETLPipeline, "_publish_all_gold_datasets", record_publish)
    orchestrator = PipelineOrchestrator(
        config=PipelineRunConfig(run_id=run_id, sources=["remotive"], quality_score_threshold=threshold),
        checkpoint_dir=str(tmp_path / "checkpoints"),
        reports_dir=str(tmp_path / "reports"),
        base_dir=str(tmp_path),
    )
    return await orchestrator.execute(), publications


async def test_failed_quality_gate_publishes_no_gold(tmp_path, monkeypatch):
    report, publications = await run_orchestrator(tmp_path, monkeypatch, "blocked", threshold=101.0)

    assert report.status == "FAILED"
    assert report.metrics.quality_gate_passed is False
    assert publications == []
    assert not (tmp_path / "gold" / "latest_generation.json").exists()


async def test_failed_quality_gate_keeps_previous_generation(tmp_path, monkeypatch):
    await run_orchestrator(tmp_path, monkeypatch, "good", threshold=75.0)
    manifest = tmp_path / "gold" / "latest_generation.json"
    previous = manifest.read_bytes()

    report, _ = await run_orchestrator(tmp_path, monkeypatch, "blocked", threshold=101.0)

    assert report.status == "FAILED"
    assert manifest.read_bytes() == previous


async def test_passing_quality_gate_publishes_gold_once(tmp_path, monkeypatch):
    report, publications = await run_orchestrator(tmp_path, monkeypatch, "good", threshold=75.0)

    assert report.status == "SUCCESS"
    assert publications == ["good"]
    assert (tmp_path / "gold" / "latest_generation.json").exists()


def test_standalone_pipeline_still_publishes_gold(tmp_path):
    LakehouseETLPipeline(local_base_dir=str(tmp_path), aws_profile=None).run_pipeline(source_data=BATCH)

    assert (tmp_path / "gold" / "latest_generation.json").exists()
