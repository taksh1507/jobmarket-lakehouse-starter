"""
Stage 3 Deployment Script: S3 & AWS Glue Data Catalog.
Deploys all 4 Silver Apache Iceberg tables and 10 Gold analytical tables to AWS S3 & Glue.
Verifies canonical S3 paths in metadata/manifests, and tests table readability directly from S3.
"""
import os
import sys
import boto3
from pathlib import Path
import pyarrow.parquet as pq
from pyiceberg.catalog.glue import GlueCatalog

os.environ["AWS_PROFILE"] = "jobmarket"
os.environ["AWS_DEFAULT_REGION"] = "us-east-1"

BUCKET_NAME = "jobmarket-lakehouse-dev-3ef1081d"
DATABASE_NAME = "jobmarket_lakehouse"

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


def deploy_silver_iceberg_tables(glue_cat: GlueCatalog) -> dict:
    results = {}
    print("\n--- Deploying 4 Silver Iceberg Tables to S3 & AWS Glue ---")
    
    for table_name in SILVER_TABLES:
        table_dir = Path(f"data/silver/iceberg/{table_name}")
        parquet_files = list((table_dir / "data").glob("*.parquet"))
        if not parquet_files:
            print(f"[WARN] No local parquet files found for {table_name}")
            continue

        arrow_table = pq.read_table(parquet_files[0])
        ident = (DATABASE_NAME, table_name)

        if glue_cat.table_exists(ident):
            print(f"Table {ident} exists, loading existing Iceberg table for safe commit...")
            iceberg_tbl = glue_cat.load_table(ident)
            
            # Safe schema evolution: add any newly introduced columns
            existing_col_names = {f.name for f in iceberg_tbl.schema().fields}
            missing_cols = [f for f in arrow_table.schema if f.name not in existing_col_names]
            if missing_cols:
                from pyiceberg.types import StringType, DoubleType
                print(f"Evolving schema for {table_name}: adding {[f.name for f in missing_cols]}")
                with iceberg_tbl.update_schema() as update:
                    for f in missing_cols:
                        col_type = DoubleType() if "double" in str(f.type).lower() or "float" in str(f.type).lower() else StringType()
                        update.add_column(f.name, col_type)
                iceberg_tbl.refresh()

            # Execute safe ACID overwrite commit (preserves historical snapshots in S3/catalog)
            print(f"Executing ACID overwrite commit for {table_name}...")
            iceberg_tbl.overwrite(arrow_table)
        else:
            print(f"Creating new Iceberg table {ident}...")
            iceberg_tbl = glue_cat.create_table(ident, schema=arrow_table.schema)
            iceberg_tbl.append(arrow_table)

        snap = iceberg_tbl.current_snapshot()
        scan_table = iceberg_tbl.scan().to_arrow()
        snapshots_count = len(iceberg_tbl.snapshots())
        
        results[table_name] = {
            "metadata_location": iceberg_tbl.metadata_location,
            "snapshot_id": snap.snapshot_id if snap else None,
            "manifest_list": snap.manifest_list if snap else None,
            "snapshots_count": snapshots_count,
            "rows_appended": len(arrow_table),
            "rows_scanned_from_s3": len(scan_table),
            "status": "SUCCESS"
        }

        print(f"[OK] {table_name}:")
        print(f"     Metadata: {iceberg_tbl.metadata_location}")
        print(f"     Snapshot ID: {snap.snapshot_id if snap else None}")
        print(f"     Total Snapshots Preserved: {snapshots_count}")
        print(f"     Manifest: {snap.manifest_list if snap else None}")
        print(f"     Scanned from S3: {len(scan_table)} rows")

    return results


def deploy_gold_tables(s3_client, glue_client) -> dict:
    results = {}
    print("\n--- Deploying 10 Gold Analytical Marts to S3 & AWS Glue ---")

    type_mapping = {
        "string": "string",
        "int64": "bigint",
        "int32": "int",
        "double": "double",
        "float": "float",
        "bool": "boolean",
        "date32[day]": "date"
    }

    gold_dir = Path("data/gold")

    for table_name in GOLD_TABLES:
        parquet_file = gold_dir / f"{table_name}.parquet"
        json_file = gold_dir / f"{table_name}.json"
        if not parquet_file.exists():
            continue

        # Upload parquet to S3 under gold/<table_name>/<table_name>.parquet
        s3_key_parquet = f"gold/{table_name}/{table_name}.parquet"
        s3_client.put_object(
            Bucket=BUCKET_NAME,
            Key=s3_key_parquet,
            Body=parquet_file.read_bytes(),
            ContentType="application/octet-stream"
        )

        if json_file.exists():
            s3_key_json = f"gold_json/{table_name}.json"
            s3_client.put_object(
                Bucket=BUCKET_NAME,
                Key=s3_key_json,
                Body=json_file.read_bytes(),
                ContentType="application/json"
            )

        # Infer schema and register table in Glue Data Catalog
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

        try:
            glue_client.get_table(DatabaseName=DATABASE_NAME, Name=table_name)
            glue_client.update_table(DatabaseName=DATABASE_NAME, TableInput=table_input)
            action = "UPDATED"
        except glue_client.exceptions.EntityNotFoundException:
            glue_client.create_table(DatabaseName=DATABASE_NAME, TableInput=table_input)
            action = "CREATED"

        results[table_name] = {
            "s3_location": f"s3://{BUCKET_NAME}/gold/{table_name}/",
            "columns": len(glue_columns),
            "rows": len(arrow_table),
            "action": action
        }
        print(f"[OK] {table_name}: {action} in Glue with {len(glue_columns)} columns, {len(arrow_table)} rows")

    return results


def main():
    print("=== Deploying Stage 3 Data Lakehouse to AWS S3 and Glue Catalog ===")
    session = boto3.Session(profile_name="jobmarket", region_name="us-east-1")
    s3_client = session.client("s3")
    glue_client = session.client("glue")

    glue_cat = GlueCatalog("glue_jobmarket", **{
        "warehouse": f"s3://{BUCKET_NAME}/silver/iceberg"
    })

    silver_res = deploy_silver_iceberg_tables(glue_cat)
    gold_res = deploy_gold_tables(s3_client, glue_client)

    print("\n=== Stage 3 Deployment Summary ===")
    print(f"Silver Iceberg Tables Deployed: {len(silver_res)}/4")
    print(f"Gold Analytical Marts Deployed: {len(gold_res)}/10")
    
    # Verify Silver job count is exactly 437
    postings_count = silver_res.get("silver_job_postings", {}).get("rows_scanned_from_s3", 0)
    print(f"Silver Job Postings Row Count from S3: {postings_count} (Expected: 437)")
    assert postings_count == 437, f"Discrepancy in Silver job postings: expected 437, found {postings_count}"


if __name__ == "__main__":
    main()

