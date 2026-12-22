"""Field-based quality scoring, quarantine and honest source reliability."""
import json

from jobmarket.spark.pipeline import LakehouseETLPipeline
from jobmarket.spark.transform import process_bronze_dataset
from dashboard.data.metrics import compute_quality_score_summary

NURSE = {"slug": "n", "title": "Ward Nurse", "company_name": "City Clinic", "location": "Pune",
         "description": "Care for patients on the day shift.", "url": "https://example.test/n"}


def test_complete_non_technical_job_scores_full_marks():
    metrics = process_bronze_dataset([{"data": [NURSE]}], "arbeitnow", "r1")["metrics"]
    assert metrics["quality_score"] == 100.0 and metrics["pass_threshold"]
    assert metrics["missing_skills_pct"] == 100.0


def test_no_data_is_unknown_and_broken_data_is_zero():
    assert process_bronze_dataset([{"data": []}], "arbeitnow", "r1")["metrics"]["quality_score"] is None
    assert process_bronze_dataset([{"data": [{"slug": "x"}]}], "arbeitnow", "r1")["metrics"]["quality_score"] == 0
    assert compute_quality_score_summary({})["latest_score"] is None


def test_quarantine_is_stored_and_failed_sources_count_against_reliability(tmp_path):
    pipeline = LakehouseETLPipeline(
        s3_bucket="mock", aws_profile="mock", local_base_dir=str(tmp_path),
        source_outcomes={"arbeitnow": {"status": "SUCCESS"}, "remotive": {"status": "FAILED"}})
    result = pipeline.run_pipeline(source_data={"arbeitnow": [{"data": [NURSE, {"slug": "no-title"}]}]})

    assert result["quarantined_records"] == 1
    (stored,) = (tmp_path / "quarantine").glob("arbeitnow_*.jsonl")
    assert "blank" in json.loads(stored.read_text(encoding="utf-8"))["error"]

    rows = json.loads((tmp_path / "gold" / "gold_source_reliability.json").read_text())
    assert {r["source"]: r["uptime_pct"] for r in rows} == {"arbeitnow": 100.0, "remotive": 0.0}
