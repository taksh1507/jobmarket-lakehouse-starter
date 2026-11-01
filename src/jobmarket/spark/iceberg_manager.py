"""
Apache Iceberg Table Manager for JobMarket Lakehouse.
Provides catalog initialization, DDL execution, table creation, and ACID MERGE INTO upserts.
"""
import logging
import os
from typing import Any, Dict, List, Optional
from jobmarket.spark.schemas import ICEBERG_DDL

logger = logging.getLogger(__name__)


class IcebergTableManager:
    """
    Manages Apache Iceberg tables in the JobMarket catalog.
    Supports local Hadoop catalog (for development/testing) and AWS Glue Data Catalog (for cloud).
    """

    def __init__(self, spark_session=None, warehouse_path: str = "data/iceberg/warehouse"):
        self.spark = spark_session
        self.warehouse_path = warehouse_path.replace("\\", "/")
        self.catalog_name = "jobmarket"

    def initialize_catalog(self) -> Dict[str, str]:
        """
        Execute Iceberg DDL to create Silver tables in the catalog.
        """
        status = {}
        if not self.spark:
            logger.warning("No SparkSession provided to IcebergTableManager. Catalog initialization deferred.")
            return status

        # Ensure database exists
        try:
            self.spark.sql(f"CREATE DATABASE IF NOT EXISTS {self.catalog_name}")
            status["database"] = "SUCCESS"
        except Exception as e:
            logger.error(f"Failed to create Iceberg database: {e}")
            status["database"] = f"FAILED: {e}"

        # Create Silver tables
        for table_name, ddl in ICEBERG_DDL.items():
            try:
                self.spark.sql(ddl)
                status[table_name] = "CREATED_OR_EXISTS"
                logger.info(f"Iceberg table verified: {table_name}")
            except Exception as e:
                logger.warning(f"Error creating Iceberg table {table_name}: {e}")
                status[table_name] = f"ERROR: {e}"

        return status

    def upsert_job_postings(self, df_updates) -> int:
        """
        Perform ACID MERGE INTO upsert on silver_job_postings.
        Keyed on canonical_job_id to prevent duplicates and handle incremental updates.
        """
        if not self.spark:
            raise RuntimeError("SparkSession is required for MERGE INTO operations.")

        target_table = f"{self.catalog_name}.silver_job_postings"
        df_updates.createOrReplaceTempView("bronze_updates_view")

        merge_sql = f"""
            MERGE INTO {target_table} AS target
            USING bronze_updates_view AS source
            ON target.canonical_job_id = source.canonical_job_id
            WHEN MATCHED AND target.content_hash != source.content_hash THEN
                UPDATE SET
                    target.content_hash = source.content_hash,
                    target.job_title = source.job_title,
                    target.company_name = source.company_name,
                    target.job_description = source.job_description,
                    target.posting_status = source.posting_status,
                    target.location = source.location,
                    target.country = source.country,
                    target.employment_type = source.employment_type,
                    target.workplace_type = source.workplace_type,
                    target.salary_min = source.salary_min,
                    target.salary_max = source.salary_max,
                    target.salary_min_original = source.salary_min_original,
                    target.salary_max_original = source.salary_max_original,
                    target.salary_currency = source.salary_currency,
                    target.salary_period = source.salary_period,
                    target.salary_min_annualized = source.salary_min_annualized,
                    target.salary_max_annualized = source.salary_max_annualized,
                    target.salary_normalization_status = source.salary_normalization_status,
                    target.required_skills = source.required_skills,
                    target.experience_level = source.experience_level,
                    target.updated_at = source.updated_at,
                    target.collected_at = source.collected_at,
                    target.job_url = source.job_url,
                    target.application_url = source.application_url,
                    target.run_id = source.run_id,
                    target.ingestion_date = source.ingestion_date
            WHEN NOT MATCHED THEN
                INSERT *
        """
        self.spark.sql(merge_sql)
        count = df_updates.count()
        logger.info(f"Successfully merged {count} records into {target_table}")
        return count

    def append_job_skills(self, df_skills) -> int:
        """Append normalized skill records to silver_job_skills."""
        if not self.spark:
            raise RuntimeError("SparkSession required")
        target_table = f"{self.catalog_name}.silver_job_skills"
        df_skills.writeTo(target_table).append()
        return df_skills.count()

    def record_run(self, df_run) -> None:
        """Record operational ingestion run."""
        if not self.spark:
            raise RuntimeError("SparkSession required")
        target_table = f"{self.catalog_name}.silver_ingestion_runs"
        df_run.writeTo(target_table).append()

    def record_quality(self, df_quality) -> None:
        """Record automated quality evaluation metrics."""
        if not self.spark:
            raise RuntimeError("SparkSession required")
        target_table = f"{self.catalog_name}.silver_data_quality"
        df_quality.writeTo(target_table).append()

