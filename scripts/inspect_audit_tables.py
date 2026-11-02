import boto3, io
import pyarrow.parquet as pq

session = boto3.Session(profile_name='jobmarket', region_name='us-east-1')
s3 = session.client('s3')
bucket = 'jobmarket-lakehouse-dev-3ef1081d'

runs_key = 'silver/iceberg/jobmarket_lakehouse.db/silver_ingestion_runs/data/00000-0-fed25d19-5dbe-4730-8555-b38d6ad8621f.parquet'
obj = s3.get_object(Bucket=bucket, Key=runs_key)
tbl = pq.read_table(io.BytesIO(obj['Body'].read())).to_pydict()
print('=== silver_ingestion_runs ===')
for i in range(len(tbl['run_id'])):
    print(f"Row {i}: run_id={tbl['run_id'][i]}, source={tbl['source'][i]}, raw={tbl['raw_records'][i]}, valid={tbl['valid_records'][i]}")

dq_key = 'silver/iceberg/jobmarket_lakehouse.db/silver_data_quality/data/00000-0-613b3f08-bc1f-4524-b80d-ee8b66a638df.parquet'
obj2 = s3.get_object(Bucket=bucket, Key=dq_key)
tbl2 = pq.read_table(io.BytesIO(obj2['Body'].read())).to_pydict()
print('\n=== silver_data_quality ===')
for i in range(len(tbl2['run_id'])):
    print(f"Row {i}: run_id={tbl2['run_id'][i]}, source={tbl2['source'][i]}, quality_score={tbl2['quality_score'][i]}")
