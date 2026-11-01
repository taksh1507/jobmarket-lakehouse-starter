"""
Schema definitions for JobMarket Lakehouse: PySpark and Apache Iceberg.
Provides strict type definitions for Silver and Gold lakehouse tables.
"""
from typing import Dict, Any

try:
    from pyspark.sql.types import (
        StructType, StructField, StringType, DoubleType, LongType,
        BooleanType, TimestampType, DateType, ArrayType, MapType
    )
    PYSPARK_AVAILABLE = True
except ImportError:
    PYSPARK_AVAILABLE = False
    StructType = Any

# -----------------------------------------------------------------------------
# 1. PySpark Schemas
# -----------------------------------------------------------------------------

def get_silver_job_postings_spark_schema():
    """Return PySpark StructType for silver_job_postings."""
    if not PYSPARK_AVAILABLE:
        return None
    return StructType([
        StructField("canonical_job_id", StringType(), False),
        StructField("source", StringType(), False),
        StructField("source_job_id", StringType(), False),
        StructField("content_hash", StringType(), False),
        StructField("company_name", StringType(), False),
        StructField("job_title", StringType(), False),
        StructField("job_description", StringType(), True),
        StructField("posting_status", StringType(), False),
        StructField("location", StringType(), True),
        StructField("country", StringType(), True),
        StructField("employment_type", StringType(), True),
        StructField("workplace_type", StringType(), True),
        StructField("salary_min", DoubleType(), True),
        StructField("salary_max", DoubleType(), True),
        StructField("salary_min_original", DoubleType(), True),
        StructField("salary_max_original", DoubleType(), True),
        StructField("salary_currency", StringType(), True),
        StructField("salary_period", StringType(), True),
        StructField("salary_min_annualized", DoubleType(), True),
        StructField("salary_max_annualized", DoubleType(), True),
        StructField("salary_normalization_status", StringType(), True),
        StructField("required_skills", ArrayType(StringType()), True),
        StructField("experience_level", StringType(), True),
        StructField("posted_at", TimestampType(), True),
        StructField("updated_at", TimestampType(), True),
        StructField("collected_at", TimestampType(), False),
        StructField("job_url", StringType(), True),
        StructField("application_url", StringType(), True),
        StructField("run_id", StringType(), False),
        StructField("ingestion_date", DateType(), False)
    ])


def get_silver_job_skills_spark_schema():
    """Return PySpark StructType for normalized silver_job_skills table."""
    if not PYSPARK_AVAILABLE:
        return None
    return StructType([
        StructField("canonical_job_id", StringType(), False),
        StructField("source", StringType(), False),
        StructField("company_name", StringType(), False),
        StructField("skill_name", StringType(), False),
        StructField("skill_category", StringType(), False),
        StructField("extracted_at", TimestampType(), False)
    ])


def get_silver_ingestion_runs_spark_schema():
    """Return PySpark StructType for operational silver_ingestion_runs table."""
    if not PYSPARK_AVAILABLE:
        return None
    return StructType([
        StructField("run_id", StringType(), False),
        StructField("source", StringType(), False),
        StructField("collection_timestamp", TimestampType(), False),
        StructField("raw_records", LongType(), False),
        StructField("valid_records", LongType(), False),
        StructField("quarantined_records", LongType(), False),
        StructField("bronze_s3_uri", StringType(), True),
        StructField("bronze_checksum", StringType(), True),
        StructField("processing_duration_seconds", DoubleType(), True),
        StructField("status", StringType(), False)
    ])


def get_silver_data_quality_spark_schema():
    """Return PySpark StructType for silver_data_quality table."""
    if not PYSPARK_AVAILABLE:
        return None
    return StructType([
        StructField("run_id", StringType(), False),
        StructField("source", StringType(), False),
        StructField("evaluated_at", TimestampType(), False),
        StructField("total_records", LongType(), False),
        StructField("valid_records", LongType(), False),
        StructField("quality_score", DoubleType(), False),
        StructField("missing_salary_pct", DoubleType(), False),
        StructField("missing_skills_pct", DoubleType(), False),
        StructField("duplicate_count", LongType(), False),
        StructField("pass_threshold", BooleanType(), False)
    ])


# -----------------------------------------------------------------------------
# 2. Apache Iceberg SQL DDL Statements (Standard Spark / Athena Iceberg DDL)
# -----------------------------------------------------------------------------

ICEBERG_DDL: Dict[str, str] = {
    "silver_job_postings": """
        CREATE TABLE IF NOT EXISTS jobmarket.silver_job_postings (
            canonical_job_id STRING,
            source STRING,
            source_job_id STRING,
            content_hash STRING,
            company_name STRING,
            job_title STRING,
            job_description STRING,
            posting_status STRING,
            location STRING,
            country STRING,
            employment_type STRING,
            workplace_type STRING,
            salary_min DOUBLE,
            salary_max DOUBLE,
            salary_min_original DOUBLE,
            salary_max_original DOUBLE,
            salary_currency STRING,
            salary_period STRING,
            salary_min_annualized DOUBLE,
            salary_max_annualized DOUBLE,
            salary_normalization_status STRING,
            required_skills ARRAY<STRING>,
            experience_level STRING,
            posted_at TIMESTAMP,
            updated_at TIMESTAMP,
            collected_at TIMESTAMP,
            job_url STRING,
            application_url STRING,
            run_id STRING,
            ingestion_date DATE
        )
        USING iceberg
        PARTITIONED BY (source, months(posted_at))
        TBLPROPERTIES (
            'format-version' = '2',
            'write.parquet.compression-codec' = 'zstd',
            'history.expire.max-snapshot-age-ms' = '604800000',
            'write.object-storage.enabled' = 'true'
        );
    """,

    "silver_job_skills": """
        CREATE TABLE IF NOT EXISTS jobmarket.silver_job_skills (
            canonical_job_id STRING,
            source STRING,
            company_name STRING,
            skill_name STRING,
            skill_category STRING,
            extracted_at TIMESTAMP
        )
        USING iceberg
        PARTITIONED BY (source, skill_category)
        TBLPROPERTIES (
            'format-version' = '2',
            'write.parquet.compression-codec' = 'zstd'
        );
    """,

    "silver_ingestion_runs": """
        CREATE TABLE IF NOT EXISTS jobmarket.silver_ingestion_runs (
            run_id STRING,
            source STRING,
            collection_timestamp TIMESTAMP,
            raw_records BIGINT,
            valid_records BIGINT,
            quarantined_records BIGINT,
            bronze_s3_uri STRING,
            bronze_checksum STRING,
            processing_duration_seconds DOUBLE,
            status STRING
        )
        USING iceberg
        PARTITIONED BY (source, years(collection_timestamp))
        TBLPROPERTIES (
            'format-version' = '2',
            'write.parquet.compression-codec' = 'zstd'
        );
    """,

    "silver_data_quality": """
        CREATE TABLE IF NOT EXISTS jobmarket.silver_data_quality (
            run_id STRING,
            source STRING,
            evaluated_at TIMESTAMP,
            total_records BIGINT,
            valid_records BIGINT,
            quality_score DOUBLE,
            missing_salary_pct DOUBLE,
            missing_skills_pct DOUBLE,
            duplicate_count BIGINT,
            pass_threshold BOOLEAN
        )
        USING iceberg
        PARTITIONED BY (source, months(evaluated_at))
        TBLPROPERTIES (
            'format-version' = '2',
            'write.parquet.compression-codec' = 'zstd'
        );
    """
}

