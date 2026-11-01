import os
import boto3
import pyarrow.parquet as pq
from pathlib import Path
from pyiceberg.catalog.glue import GlueCatalog

os.environ["AWS_PROFILE"] = "jobmarket"
os.environ["AWS_DEFAULT_REGION"] = "us-east-1"

bucket = "jobmarket-lakehouse-dev-3ef1081d"
db_name = "jobmarket_lakehouse"

glue_cat = GlueCatalog("glue_jobmarket", **{
    "warehouse": f"s3://{bucket}/silver/iceberg"
})

name = "silver_data_quality"
parquet_file = list(Path(f"data/silver/iceberg/{name}/data").glob("*.parquet"))[0]
arrow_tbl = pq.read_table(parquet_file)

ident = (db_name, name)
if glue_cat.table_exists(ident):
    glue_cat.drop_table(ident)

print(f"Creating Iceberg table {ident} directly in AWS Glue with S3 warehouse...")
ice_tbl = glue_cat.create_table(ident, schema=arrow_tbl.schema)
print("Table created! Appending data...")
ice_tbl.append(arrow_tbl)
print("Data appended successfully!")
print("Metadata location:", ice_tbl.metadata_location)
snap = ice_tbl.current_snapshot()
print("Snapshot ID:", snap.snapshot_id)
print("Manifest list:", snap.manifest_list)

# Verify table readability directly through PyIceberg
read_back = ice_tbl.scan().to_arrow()
print("Verified readability from S3! Row count:", len(read_back))

