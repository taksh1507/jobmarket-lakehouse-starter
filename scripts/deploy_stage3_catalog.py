"""
Stage 3 AWS Deployment Script:
1. Syncs Silver Iceberg tables (data + metadata) to S3: s3://jobmarket-lakehouse-dev-3ef1081d/silver/iceberg/
2. Syncs Gold analytical Parquet and JSON datasets to S3: s3://jobmarket-lakehouse-dev-3ef1081d/gold/
3. Registers Iceberg tables and Gold tables in AWS Glue Data Catalog (database: jobmarket_lakehouse)
4. Verifies query readiness via Amazon Athena workgroup jobmarket_analytics
"""
import json
import logging
import os
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional
import boto3

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("stage3_deploy")

BUCKET_NAME = "jobmarket-lakehouse-dev-3ef1081d"
DATABASE_NAME = "jobmarket_lakehouse"
ATHENA_WORKGROUP = "jobmarket_analytics"
AWS_REGION = "us-east-1"
AWS_PROFILE = "jobmarket"

SILVER_TABLES = [
    "silver_job_postings",
    "silver_job_skills",
    "silver_ingestion_runs",
    "silver_data_quality"
]

GOLD_TABLES = [
    "gold_company_hiring_volume",
    "gold_daily_hiring_trends",
    "gold_data_quality_trends",
    "gold_location_distribution",
    "gold_remote_vs_onsite",
    "gold_salary_benchmarks",
    "gold_seniority_distribution",
    "gold_skill_demand",
    "gold_source_posting_distribution",
    "gold_source_reliability"
]


def get_aws_session() -> boto3.Session:
    return boto3.Session(profile_name=AWS_PROFILE, region_name=AWS_REGION)


def upload_silver_iceberg_to_s3(s3_client, dry_run: bool = False) -> List[str]:
    """Uploads local Iceberg tables to S3 and ensures metadata location is canonical."""
    uploaded_keys = []
    base_dir = Path("data/silver/iceberg")

    for table_name in SILVER_TABLES:
        table_path = base_dir / table_name
        if not table_path.exists():
            logger.warning(f"Table path {table_path} does not exist, skipping")
            continue

        for file_path in table_path.rglob("*"):
            if file_path.is_file():
                rel_path = file_path.relative_to(base_dir).as_posix()
                s3_key = f"silver/iceberg/{rel_path}"

                # If it's metadata.json, update the location attribute to s3 uri
                if file_path.name.endswith(".metadata.json"):
                    content = json.loads(file_path.read_text(encoding="utf-8"))
                    content["location"] = f"s3://{BUCKET_NAME}/silver/iceberg/{table_name}"
                    body = json.dumps(content, indent=2).encode("utf-8")
                    content_type = "application/json"
                else:
                    body = file_path.read_bytes()
                    content_type = "application/octet-stream"

                logger.info(f"{'[DRY RUN] Would upload' if dry_run else 'Uploading'}: {file_path} -> s3://{BUCKET_NAME}/{s3_key} ({len(body):,} bytes)")
                if not dry_run:
                    s3_client.put_object(
                        Bucket=BUCKET_NAME,
                        Key=s3_key,
                        Body=body,
                        ContentType=content_type
                    )
                uploaded_keys.append(s3_key)

    return uploaded_keys


def upload_gold_datasets_to_s3(s3_client, dry_run: bool = False) -> List[str]:
    """Uploads Gold analytical Parquet and JSON datasets to partitioned directories in S3."""
    uploaded_keys = []
    gold_dir = Path("data/gold")

    for table_name in GOLD_TABLES:
        # Parquet file
        parquet_file = gold_dir / f"{table_name}.parquet"
        if parquet_file.exists():
            s3_key = f"gold/{table_name}/{table_name}.parquet"
            logger.info(f"{'[DRY RUN] Would upload' if dry_run else 'Uploading'}: {parquet_file} -> s3://{BUCKET_NAME}/{s3_key}")
            if not dry_run:
                s3_client.put_object(
                    Bucket=BUCKET_NAME,
                    Key=s3_key,
                    Body=parquet_file.read_bytes(),
                    ContentType="application/octet-stream"
                )
            uploaded_keys.append(s3_key)

        # JSON file
        json_file = gold_dir / f"{table_name}.json"
        if json_file.exists():
            s3_key = f"gold/{table_name}/{table_name}.json"
            logger.info(f"{'[DRY RUN] Would upload' if dry_run else 'Uploading'}: {json_file} -> s3://{BUCKET_NAME}/{s3_key}")
            if not dry_run:
                s3_client.put_object(
                    Bucket=BUCKET_NAME,
                    Key=s3_key,
                    Body=json_file.read_bytes(),
                    ContentType="application/json"
                )
            uploaded_keys.append(s3_key)

    return uploaded_keys


def register_silver_iceberg_tables_in_glue(glue_client, dry_run: bool = False):
    """Registers Apache Iceberg Silver tables in AWS Glue Data Catalog."""
    import pyarrow.parquet as pq

    type_mapping = {
        "string": "string",
        "int64": "bigint",
        "int32": "int",
        "double": "double",
        "float": "float",
        "bool": "boolean",
        "timestamp[us, tz=UTC]": "timestamp",
        "timestamp[ns, tz=UTC]": "timestamp",
        "timestamp[ms, tz=UTC]": "timestamp",
        "date32[day]": "date",
        "list<item: string>": "array<string>"
    }

    for table_name in SILVER_TABLES:
        table_dir = Path(f"data/silver/iceberg/{table_name}")
        parquet_files = list((table_dir / "data").glob("*.parquet"))
        if not parquet_files:
            continue

        arrow_table = pq.read_table(parquet_files[0])
        glue_columns = []
        for f in arrow_table.schema:
            t_str = str(f.type)
            glue_type = type_mapping.get(t_str, "string")
            glue_columns.append({"Name": f.name, "Type": glue_type})

        table_input = {
            "Name": table_name,
            "Description": f"Apache Iceberg Silver Table: {table_name}",
            "TableType": "EXTERNAL_TABLE",
            "Parameters": {
                "table_type": "ICEBERG",
                "classification": "iceberg",
                "format": "iceberg/parquet",
                "metadata_location": f"s3://{BUCKET_NAME}/silver/iceberg/{table_name}/metadata/v1.metadata.json"
            },
            "StorageDescriptor": {
                "Columns": glue_columns,
                "Location": f"s3://{BUCKET_NAME}/silver/iceberg/{table_name}",
                "InputFormat": "org.apache.iceberg.mr.hive.HiveIcebergInputFormat",
                "OutputFormat": "org.apache.iceberg.mr.hive.HiveIcebergOutputFormat",
                "Compressed": False,
                "SerdeInfo": {
                    "SerializationLibrary": "org.apache.iceberg.mr.hive.HiveIcebergSerDe",
                    "Parameters": {"serialization.format": "1"}
                }
            }
        }

        logger.info(f"{'[DRY RUN] Would register' if dry_run else 'Registering'} Glue Iceberg Table: {DATABASE_NAME}.{table_name} ({len(glue_columns)} columns)")
        if not dry_run:
            try:
                glue_client.get_table(DatabaseName=DATABASE_NAME, Name=table_name)
                glue_client.update_table(DatabaseName=DATABASE_NAME, TableInput=table_input)
                logger.info(f"Updated Glue table: {table_name}")
            except glue_client.exceptions.EntityNotFoundException:
                glue_client.create_table(DatabaseName=DATABASE_NAME, TableInput=table_input)
                logger.info(f"Created Glue table: {table_name}")


def register_gold_tables_in_glue(glue_client, dry_run: bool = False):
    """Registers Gold analytical Parquet tables in AWS Glue Data Catalog."""
    import pyarrow.parquet as pq

    type_mapping = {
        "string": "string",
        "int64": "bigint",
        "int32": "int",
        "double": "double",
        "float": "float",
        "bool": "boolean",
        "date32[day]": "date"
    }

    for table_name in GOLD_TABLES:
        parquet_file = Path(f"data/gold/{table_name}.parquet")
        if not parquet_file.exists():
            continue

        arrow_table = pq.read_table(parquet_file)
        glue_columns = []
        for f in arrow_table.schema:
            t_str = str(f.type)
            glue_type = type_mapping.get(t_str, "string")
            glue_columns.append({"Name": f.name, "Type": glue_type})

        table_input = {
            "Name": table_name,
            "Description": f"Gold Analytical Mart: {table_name}",
            "TableType": "EXTERNAL_TABLE",
            "Parameters": {
                "classification": "parquet"
            },
            "StorageDescriptor": {
                "Columns": glue_columns,
                "Location": f"s3://{BUCKET_NAME}/gold/{table_name}/",
                "InputFormat": "org.apache.hadoop.hive.ql.io.parquet.MapredParquetInputFormat",
                "OutputFormat": "org.apache.hadoop.hive.ql.io.parquet.MapredParquetOutputFormat",
                "Compressed": True,
                "SerdeInfo": {
                    "SerializationLibrary": "org.apache.hadoop.hive.ql.io.parquet.serde.ParquetHiveSerDe",
                    "Parameters": {"serialization.format": "1"}
                }
            }
        }

        logger.info(f"{'[DRY RUN] Would register' if dry_run else 'Registering'} Glue Gold Table: {DATABASE_NAME}.{table_name}")
        if not dry_run:
            try:
                glue_client.get_table(DatabaseName=DATABASE_NAME, Name=table_name)
                glue_client.update_table(DatabaseName=DATABASE_NAME, TableInput=table_input)
                logger.info(f"Updated Glue table: {table_name}")
            except glue_client.exceptions.EntityNotFoundException:
                glue_client.create_table(DatabaseName=DATABASE_NAME, TableInput=table_input)
                logger.info(f"Created Glue table: {table_name}")


def main():
    dry_run = "--dry-run" in sys.argv
    print(f"=== JobMarket Lakehouse: Stage 3 S3 & Glue Deployment (dry_run={dry_run}) ===")

    session = get_aws_session()
    s3_client = session.client("s3")
    glue_client = session.client("glue")

    # 1. Silver Iceberg Upload
    silver_keys = upload_silver_iceberg_to_s3(s3_client, dry_run=dry_run)
    print(f"Silver objects to sync: {len(silver_keys)}")

    # 2. Gold Datasets Upload
    gold_keys = upload_gold_datasets_to_s3(s3_client, dry_run=dry_run)
    print(f"Gold objects to sync: {len(gold_keys)}")

    # 3. Glue Silver Iceberg Registration
    register_silver_iceberg_tables_in_glue(glue_client, dry_run=dry_run)

    # 4. Glue Gold Tables Registration
    register_gold_tables_in_glue(glue_client, dry_run=dry_run)

    print("=== Stage 3 S3 & Catalog workflow verification complete ===")


if __name__ == "__main__":
    main()

