"""
Preflight read-only inspection script for Stage 5.5B.
Inspects S3, Glue, and Iceberg snapshots without paid Athena queries.
"""
import json
import boto3

session = boto3.Session(profile_name="jobmarket", region_name="us-east-1")
glue = session.client("glue")
s3 = session.client("s3")
bucket = "jobmarket-lakehouse-dev-3ef1081d"

print("=== Glue Iceberg Tables Baseline ===")
silver_tables = ["silver_job_postings", "silver_job_skills", "silver_ingestion_runs", "silver_data_quality"]
baseline_info = {}

for tbl in silver_tables:
    res = glue.get_table(DatabaseName="jobmarket_lakehouse", Name=tbl)
    params = res["Table"].get("Parameters", {})
    meta_loc = params.get("metadata_location", "")
    
    # Read Iceberg metadata JSON from S3
    if meta_loc.startswith(f"s3://{bucket}/"):
        s3_key = meta_loc[len(f"s3://{bucket}/"):]
        obj = s3.get_object(Bucket=bucket, Key=s3_key)
        meta_json = json.loads(obj["Body"].read().decode("utf-8"))
        current_snapshot = meta_json.get("current-snapshot-id")
        snapshots = meta_json.get("snapshots", [])
        version = meta_loc.split("/")[-1]
        
        # Read summary of current snapshot if available
        summary = {}
        for s in snapshots:
            if s.get("snapshot-id") == current_snapshot:
                summary = s.get("summary", {})
                break
                
        baseline_info[tbl] = {
            "metadata_location": meta_loc,
            "version": version,
            "current_snapshot_id": str(current_snapshot),
            "total_records": summary.get("total-records", "N/A"),
            "total_data_files": summary.get("total-data-files", "N/A"),
        }
        print(f"[{tbl}]")
        print(f"  Version: {version}")
        print(f"  Snapshot ID: {current_snapshot}")
        print(f"  Total Records: {summary.get('total-records', 'N/A')}")
        print(f"  Total Data Files: {summary.get('total-data-files', 'N/A')}")
        print(f"  Metadata URI: {meta_loc}")

print("\n=== Gold Analytical Marts Baseline ===")
gold_marts = [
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
gold_info = {}
for gm in gold_marts:
    prefix = f"gold/{gm}/"
    res = s3.list_objects_v2(Bucket=bucket, Prefix=prefix)
    contents = res.get("Contents", [])
    if contents:
        latest = sorted(contents, key=lambda x: x["LastModified"])[-1]
        gold_info[gm] = {
            "key": latest["Key"],
            "size": latest["Size"],
            "last_modified": str(latest["LastModified"]),
            "etag": latest["ETag"]
        }
        print(f"[{gm}] Key: {latest['Key']} | Size: {latest['Size']} B | ETag: {latest['ETag']}")
    else:
        print(f"[{gm}] No objects found under {prefix}!")

print("\n=== Overall S3 Object Count & Volume ===")
paginator = s3.get_paginator("list_objects_v2")
total_objs = 0
total_bytes = 0
for page in paginator.paginate(Bucket=bucket):
    for obj in page.get("Contents", []):
        total_objs += 1
        total_bytes += obj["Size"]

print(f"Total S3 Objects: {total_objs}")
print(f"Total S3 Volume: {total_bytes} bytes ({total_bytes / (1024*1024):.2f} MB)")

