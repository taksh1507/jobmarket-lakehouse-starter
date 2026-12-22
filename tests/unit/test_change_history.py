"""Change detection, version history and safe publication."""
import pyarrow.parquet as pq
import pytest

from jobmarket.spark.pipeline import LakehouseETLPipeline

JOB = {"slug": "a", "title": "Python Engineer", "company_name": "Acme", "description": "Python " + "x" * 600,
       "location": "Berlin", "job_types": ["full-time"], "url": "https://example.test/a"}


def run(tmp_path, job):
    pipeline = LakehouseETLPipeline(s3_bucket="mock", aws_profile="mock", local_base_dir=str(tmp_path))
    return pipeline, pipeline.run_pipeline(source_data={"arbeitnow": [{"data": [job]}]})


def table(tmp_path, name):
    (path,) = (tmp_path / "silver" / "iceberg" / name / "data").glob("*.parquet")
    return pq.read_table(path).to_pylist()


@pytest.mark.parametrize("change", [
    {"job_types": ["contract"]},
    {"description": "Python " + "x" * 600 + " now requires five years"},
    {"url": "https://example.test/apply-here"},
    {"remote": True},
])
def test_material_change_is_an_update_and_keeps_the_old_version(tmp_path, change):
    run(tmp_path, JOB)
    _, again = run(tmp_path, JOB)
    assert again["unchanged_records"] == 1 and again["updated_records"] == 0

    _, changed = run(tmp_path, {**JOB, **change})
    assert changed["updated_records"] == 1
    (old,) = table(tmp_path, "silver_job_history")
    assert old["superseded_at"] is not None and old["job_url"] == JOB["url"]


def test_dropped_skill_does_not_linger(tmp_path):
    run(tmp_path, {**JOB, "description": "Python and Terraform"})
    run(tmp_path, {**JOB, "description": "Python only"})
    assert [s["skill_name"] for s in table(tmp_path, "silver_job_skills")] == ["Python"]


def test_failed_gold_publication_keeps_the_previous_generation(tmp_path, monkeypatch):
    pipeline, _ = run(tmp_path, JOB)
    before = {p.name: p.read_bytes() for p in pipeline.gold_dir.iterdir() if p.is_file()}
    original = LakehouseETLPipeline._write_gold_dataset
    calls = []

    def fail_on_third(self, name, records):
        calls.append(name)
        if len(calls) == 3:
            raise OSError("disk full")
        return original(self, name, records)

    monkeypatch.setattr(LakehouseETLPipeline, "_write_gold_dataset", fail_on_third)
    with pytest.raises(OSError):
        run(tmp_path, {**JOB, "title": "Staff Python Engineer"})
    assert {p.name: p.read_bytes() for p in pipeline.gold_dir.iterdir() if p.is_file()} == before
