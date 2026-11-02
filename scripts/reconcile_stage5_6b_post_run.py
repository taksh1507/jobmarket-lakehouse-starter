"""
Post-run read-only reconciliation script for Stage 5.6B.
Inspects S3, Glue, Iceberg snapshots, and Gold marts without paid Athena queries.
"""
import json
import boto3

session = boto3.Session(profile_name="jobmarket", region_name="us-east-1")
glue = session.client("glue")
s3 = session.client("s3")
bucket = "jobmarket-lakehouse-dev-3ef1081d"

print("=================================================================")
print("=== STAGE 5.6B: CLOUD RECONCILIATION AUDIT ===")
print("=================================================================")

# 1. Bronze Verification
print("\n--- 1. Bronze Layer Verification ---")
run_id = "run_1793618312_634cac"
resp = s3.list_objects_v2(Bucket=bucket, Prefix="bronze/source=arbeitnow/")
bronze_keys = [o["Key"] for o in resp.get("Contents", []) if run_id in o["Key"]]
print(f"Bronze keys for run {run_id}: {bronze_keys}")

manifest_resp = s3.list_objects_v2(Bucket=bucket, Prefix="manifests/source=arbeitnow/")
manifest_keys = [o["Key"] for o in manifest_resp.get("Contents", []) if run_id in o["Key"]]
print(f"Manifest keys for run {run_id}: {manifest_keys}")

if manifest_keys:
    man_obj = s3.get_object(Bucket=bucket, Key=manifest_keys[0])
    man_data = json.loads(man_obj["Body"].read().decode("utf-8"))
    print(f"Manifest Content:")
    print(f"  run_id: {man_data.get('run_id')}")
    print(f"  source: {man_data.get('source')}")
    print(f"  record_count: {man_data.get('record_count')}")
    print(f"  http_status: {man_data.get('http_status')}")
    print(f"  payload_checksum: {man_data.get('payload_checksum')}")

# 2. Silver Iceberg Verification
print("\n--- 2. Silver Iceberg Tables Verification ---")
silver_tables = ["silver_job_postings", "silver_job_skills", "silver_ingestion_runs", "silver_data_quality"]

for tbl in silver_tables:
    res = glue.get_table(DatabaseName="jobmarket_lakehouse", Name=tbl)
    params = res["Table"].get("Parameters", {})
    meta_loc = params.get("metadata_location", "")
    
    if meta_loc.startswith(f"s3://{bucket}/"):
        s3_key = meta_loc[len(f"s3://{bucket}/"):]
        obj = s3.get_object(Bucket=bucket, Key=s3_key)
        meta_json = json.loads(obj["Body"].read().decode("utf-8"))
        current_snapshot = meta_json.get("current-snapshot-id")
        snapshots = meta_json.get("snapshots", [])
        version = meta_loc.split("/")[-1]
        
        summary = {}
        for s in snapshots:
            if s.get("snapshot-id") == current_snapshot:
                summary = s.get("summary", {})
                break
                
        print(f"[{tbl}]")
        print(f"  Version: {version}")
        print(f"  Snapshot ID: {current_snapshot}")
        print(f"  Total Records: {summary.get('total-records', 'N/A')}")
        print(f"  Total Data Files: {summary.get('total-data-files', 'N/A')}")
        print(f"  Metadata URI: {meta_loc}")

# 3. Gold Analytical Marts & Manifest Verification
print("\n--- 3. Gold Analytical Marts & Manifest Verification ---")
try:
    gen_obj = s3.get_object(Bucket=bucket, Key="gold/latest_generation.json")
    gen_data = json.loads(gen_obj["Body"].read().decode("utf-8"))
    print("Gold Generation Manifest (gold/latest_generation.json):")
    print(f"  Generation ID: {gen_data.get('generation_id')}")
    print(f"  Status: {gen_data.get('status')}")
    print(f"  Created At: {gen_data.get('created_at')}")
    print(f"  Datasets Count: {gen_data.get('datasets_count')}")
    print("  Datasets Breakdown:")
    for d_name, d_meta in gen_data.get("datasets", {}).items():
        print(f"    - {d_name}: {d_meta.get('records_count')} records ({d_meta.get('file_size_bytes')} bytes)")
except Exception as e:
    print(f"Could not read gold/latest_generation.json: {e}")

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
print("\nIndividual Gold Mart S3 Objects:")
for gm in gold_marts:
    prefix = f"gold/{gm}/"
    res = s3.list_objects_v2(Bucket=bucket, Prefix=prefix)
    contents = res.get("Contents", [])
    if contents:
        latest = sorted(contents, key=lambda x: x["LastModified"])[-1]
        print(f"[{gm}] Key: {latest['Key']} | Size: {latest['Size']} B | ETag: {latest['ETag']} | LastMod: {latest['LastModified']}")

# 4. Total S3 Inventory
print("\n--- 4. S3 Object Count & Storage Volume ---")
paginator = s3.get_paginator("list_objects_v2")
total_objs = 0
total_bytes = 0
for page in paginator.paginate(Bucket=bucket):
    for obj in page.get("Contents", []):
        total_objs += 1
        total_bytes += obj["Size"]

print(f"Total S3 Objects: {total_objs}")
print(f"Total S3 Volume: {total_bytes} bytes ({total_bytes / (1024*1024):.2f} MB)")

