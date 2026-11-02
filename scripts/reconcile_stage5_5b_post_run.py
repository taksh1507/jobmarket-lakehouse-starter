"""
Post-run AWS Reconciliation Script for Stage 5.5B.
Executes read-only inspection of Bronze S3, Silver Iceberg tables, Gold Parquet marts, and Glue Catalog.
NO paid Athena queries are executed.
"""
import io
import json
import boto3
import pyarrow.parquet as pq

session = boto3.Session(profile_name="jobmarket", region_name="us-east-1")
s3 = session.client("s3")
glue = session.client("glue")
bucket = "jobmarket-lakehouse-dev-3ef1081d"

reconciliation = {
    "bronze": {},
    "silver": {},
    "gold": {},
    "inventory": {}
}

print("======================================================================")
print("             STAGE 5.5B POST-RUN AWS CLOUD RECONCILIATION             ")
print("======================================================================")

# 1. Bronze Verification
bronze_prefix = "bronze/source=arbeitnow/year=2026/month=11/day=02/"
res_bronze = s3.list_objects_v2(Bucket=bucket, Prefix=bronze_prefix)
bronze_files = res_bronze.get("Contents", [])
print("\n--- 1. Bronze Verification ---")
print(f"Bronze objects found under {bronze_prefix}: {len(bronze_files)}")
for f in bronze_files:
    print(f"  Key: {f['Key']} | Size: {f['Size']} B | Modified: {f['LastModified']}")

# Find the run_id=fc19fe9612f4 payload
payload_key = "bronze/source=arbeitnow/year=2026/month=11/day=02/run_id=fc19fe9612f4/payload.json"
manifest_key = "manifests/source=arbeitnow/year=2026/month=11/day=02/run_id=fc19fe9612f4/manifest.json"

payload_obj = s3.get_object(Bucket=bucket, Key=payload_key)
payload_json = json.loads(payload_obj["Body"].read().decode("utf-8"))
items = payload_json.get("data", payload_json) if isinstance(payload_json, dict) else payload_json
print(f"\nPayload Key: {payload_key}")
print(f"Payload records count: {len(items)}")

manifest_obj = s3.get_object(Bucket=bucket, Key=manifest_key)
manifest_json = json.loads(manifest_obj["Body"].read().decode("utf-8"))
print(f"Manifest record_count: {manifest_json.get('record_count')}")
print(f"Manifest status: {manifest_json.get('status')}")
print(f"Manifest checksum: {manifest_json.get('checksum')}")

reconciliation["bronze"] = {
    "payload_key": payload_key,
    "payload_size_bytes": payload_obj["ContentLength"],
    "records_in_payload": len(items),
    "manifest_record_count": manifest_json.get("record_count"),
    "manifest_status": manifest_json.get("status")
}

# 2. Silver Iceberg Verification
print("\n--- 2. Silver Iceberg Verification ---")
silver_tables = ["silver_job_postings", "silver_job_skills", "silver_ingestion_runs", "silver_data_quality"]

for tbl in silver_tables:
    res = glue.get_table(DatabaseName="jobmarket_lakehouse", Name=tbl)
    params = res["Table"].get("Parameters", {})
    meta_loc = params.get("metadata_location", "")
    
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
            
    # Read actual parquet data file pointed to by table
    tbl_prefix = f"silver/iceberg/jobmarket_lakehouse.db/{tbl}/data/"
    data_res = s3.list_objects_v2(Bucket=bucket, Prefix=tbl_prefix)
    data_files = data_res.get("Contents", [])
    latest_data = sorted(data_files, key=lambda x: x["LastModified"])[-1]
    
    # Read row count from Parquet
    pq_obj = s3.get_object(Bucket=bucket, Key=latest_data["Key"])
    pq_tbl = pq.read_table(io.BytesIO(pq_obj["Body"].read()))
    actual_rows = len(pq_tbl)
    
    print(f"[{tbl}]")
    print(f"  Version: {version}")
    print(f"  Snapshot ID: {current_snapshot}")
    print(f"  Total Snapshots History: {len(snapshots)}")
    print(f"  Iceberg Summary total-records: {summary.get('total-records')}")
    print(f"  Actual Parquet Rows: {actual_rows}")
    print(f"  Parquet File: {latest_data['Key']}")
    
    reconciliation["silver"][tbl] = {
        "version": version,
        "current_snapshot_id": str(current_snapshot),
        "total_snapshots": len(snapshots),
        "metadata_records": summary.get("total-records"),
        "actual_parquet_rows": actual_rows,
        "parquet_file": latest_data["Key"]
    }

# 3. Gold Analytical Marts Verification
print("\n--- 3. Gold Analytical Marts Verification ---")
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

for gm in gold_marts:
    prefix = f"gold/{gm}/"
    res = s3.list_objects_v2(Bucket=bucket, Prefix=prefix)
    contents = res.get("Contents", [])
    latest = sorted(contents, key=lambda x: x["LastModified"])[-1]
    
    obj = s3.get_object(Bucket=bucket, Key=latest["Key"])
    table = pq.read_table(io.BytesIO(obj["Body"].read()))
    num_rows = len(table)
    columns = table.column_names
    
    print(f"[{gm}] Rows: {num_rows} | Cols: {len(columns)} | ETag: {latest['ETag']} | Modified: {latest['LastModified']}")
    
    reconciliation["gold"][gm] = {
        "key": latest["Key"],
        "rows": num_rows,
        "cols": len(columns),
        "etag": latest["ETag"],
        "last_modified": str(latest["LastModified"])
    }
    
    # Check specific aggregations
    if gm == "gold_source_posting_distribution":
        src_df = table.to_pydict()
        total_postings = sum(src_df["total_postings"])
        print(f"  -> Total postings across sources in {gm}: {total_postings}")
        reconciliation["gold"][gm]["aggregated_total_postings"] = total_postings

# 4. S3 Inventory Summary
print("\n--- 4. Overall S3 Inventory ---")
paginator = s3.get_paginator("list_objects_v2")
total_objs = 0
total_bytes = 0
for page in paginator.paginate(Bucket=bucket):
    for obj in page.get("Contents", []):
        total_objs += 1
        total_bytes += obj["Size"]

print(f"Total S3 Objects: {total_objs} (Delta: +{total_objs - 206})")
print(f"Total S3 Volume: {total_bytes} bytes ({total_bytes / (1024*1024):.2f} MB)")

reconciliation["inventory"] = {
    "total_s3_objects": total_objs,
    "total_s3_bytes": total_bytes,
    "delta_objects": total_objs - 206
}

out_path = "data/stage5_5b_reconciliation.json"
with open(out_path, "w") as f:
    json.dump(reconciliation, f, indent=2)
print(f"\nSaved reconciliation data to {out_path}")
