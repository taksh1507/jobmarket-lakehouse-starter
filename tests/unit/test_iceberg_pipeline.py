"""
Unit tests for Apache Iceberg metadata, schemas, and end-to-end pipeline execution.
"""
from pathlib import Path
import tempfile
import pyarrow as pa
import pytest
from jobmarket.spark.pipeline import LakehouseETLPipeline, create_iceberg_v2_metadata
from jobmarket.spark.schemas import (
    get_silver_job_postings_spark_schema,
    get_silver_job_skills_spark_schema,
    ICEBERG_DDL
)


def test_iceberg_ddl_presence():
    assert "silver_job_postings" in ICEBERG_DDL
    assert "silver_job_skills" in ICEBERG_DDL
    assert "silver_ingestion_runs" in ICEBERG_DDL
    assert "silver_data_quality" in ICEBERG_DDL

    assert "PARTITIONED BY (source, months(posted_at))" in ICEBERG_DDL["silver_job_postings"]
    assert "'format-version' = '2'" in ICEBERG_DDL["silver_job_postings"]


def test_create_iceberg_v2_metadata():
    schema = pa.schema([
        pa.field("canonical_job_id", pa.string(), nullable=False),
        pa.field("source", pa.string(), nullable=False),
        pa.field("salary_max", pa.float64(), nullable=True),
        pa.field("required_skills", pa.list_(pa.string()), nullable=True)
    ])

    meta = create_iceberg_v2_metadata(
        table_name="test_table",
        location="/tmp/lakehouse/test_table",
        schema=schema,
        partition_field="source"
    )

    assert meta["format-version"] == 2
    assert meta["location"] == "/tmp/lakehouse/test_table"
    assert len(meta["schemas"][0]["fields"]) == 4
    assert meta["partition-specs"][0]["fields"][0]["name"] == "source"
    assert meta["properties"]["table_type"] == "ICEBERG"


def test_pipeline_local_execution_mock():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp_dir:
        pipeline = LakehouseETLPipeline(
            s3_bucket="mock-bucket",
            aws_profile="mock-profile",
            local_base_dir=tmp_dir
        )

        mock_payloads = {
            "greenhouse": [
                {
                    "data": {
                        "jobs": [
                            {"id": 1, "title": "Senior Python Engineer", "company_name": "Lakehouse Co"}
                        ]
                    }
                }
            ],
            "lever": [
                [
                    {"id": 2, "text": "AWS Cloud Specialist", "company_name": "Cloud Corp"}
                ]
            ]
        }

        summary = pipeline.run_pipeline(source_data=mock_payloads)
        assert summary["raw_records"] == 2
        assert summary["unique_silver_records"] == 2
        assert summary["gold_datasets_count"] == 10

        # Verify Iceberg directories and metadata
        postings_meta = Path(tmp_dir) / "silver" / "iceberg" / "silver_job_postings" / "metadata" / "v1.metadata.json"
        assert postings_meta.exists()

        # Verify Gold parquet
        gold_skills = Path(tmp_dir) / "gold" / "gold_skill_demand.parquet"
        assert gold_skills.exists()
