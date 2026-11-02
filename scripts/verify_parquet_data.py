import boto3
import io
import pyarrow.parquet as pq
import pyarrow.compute as pc

session = boto3.Session(profile_name='jobmarket', region_name='us-east-1')
s3 = session.client('s3')
bucket = 'jobmarket-lakehouse-dev-3ef1081d'

# 1. Postings verification
key_postings = 'silver/iceberg/jobmarket_lakehouse.db/silver_job_postings/data/00000-0-abc131d8-b8aa-4a82-8a6e-276830b4971a.parquet'
obj = s3.get_object(Bucket=bucket, Key=key_postings)
tbl = pq.read_table(io.BytesIO(obj['Body'].read()))
total_rows = tbl.num_rows
unique_ids = len(pc.unique(tbl['canonical_job_id']))
print(f"=== Silver Job Postings Parquet Audit ===")
print(f"Total Postings Rows: {total_rows}")
print(f"Unique Canonical Job IDs: {unique_ids}")
print(f"Duplicate Count: {total_rows - unique_ids}")

counts = pc.value_counts(tbl['source'])
print("Postings Count by Source:")
for entry in counts.to_pylist():
    print(f"  {entry['values']}: {entry['counts']}")

# 2. Skills verification
key_skills = 'silver/iceberg/jobmarket_lakehouse.db/silver_job_skills/data/00000-0-2626de29-caff-43ea-8ea1-c8c6a99d553c.parquet'
# Find latest skills parquet
resp = s3.list_objects_v2(Bucket=bucket, Prefix='silver/iceberg/jobmarket_lakehouse.db/silver_job_skills/data/')
latest_skills = sorted(resp.get('Contents', []), key=lambda x: x['LastModified'])[-1]
obj_sk = s3.get_object(Bucket=bucket, Key=latest_skills['Key'])
tbl_sk = pq.read_table(io.BytesIO(obj_sk['Body'].read()))
print(f"\n=== Silver Job Skills Parquet Audit ===")
print(f"Key: {latest_skills['Key']}")
print(f"Total Skills Rows: {tbl_sk.num_rows}")
unique_sk_jobs = len(pc.unique(tbl_sk['canonical_job_id']))
print(f"Unique Job IDs in Skills: {unique_sk_jobs}")

# 3. Gold Source Posting Distribution verification
key_gold_src = 'gold/gold_source_posting_distribution/gold_source_posting_distribution.parquet'
obj_g = s3.get_object(Bucket=bucket, Key=key_gold_src)
tbl_g = pq.read_table(io.BytesIO(obj_g['Body'].read()))
print(f"\n=== Gold Source Posting Distribution Audit ===")
for entry in tbl_g.to_pylist():
    print(f"  {entry}")

