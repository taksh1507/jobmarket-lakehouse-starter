"""Verify all S3 manifests, payload sizes, and SHA-256 checksums."""
import boto3
import json
import hashlib

def main():
    session = boto3.Session(profile_name='jobmarket', region_name='us-east-1')
    s3 = session.client('s3')
    bucket = 'jobmarket-lakehouse-dev-3ef1081d'

    sources = ['greenhouse', 'lever', 'ashby', 'smartrecruiters', 'breezy', 'himalayas', 'remotive', 'arbeitnow']
    
    # List manifests
    resp = s3.list_objects_v2(Bucket=bucket, Prefix='manifests/')
    manifest_keys = [o['Key'] for o in resp.get('Contents', []) if o['Key'].endswith('manifest.json')]

    source_manifests = {}
    for k in manifest_keys:
        for s in sources:
            if f'source={s}/' in k:
                source_manifests[s] = k

    print(f"| Source | Run ID | Records | Bronze Size (Bytes) | Checksum Match | SHA-256 Digest (Truncated) |")
    print(f"| :--- | :--- | :--- | :--- | :--- | :--- |")

    total_records = 0
    total_bytes = 0

    for s in sources:
        k = source_manifests.get(s)
        if not k:
            print(f"| {s} | - | - | - | MISSING | - |")
            continue
        m_body = json.loads(s3.get_object(Bucket=bucket, Key=k)['Body'].read().decode('utf-8'))
        bronze_key = m_body['s3_object_key']
        payload = s3.get_object(Bucket=bucket, Key=bronze_key)['Body'].read()
        calc_sha = hashlib.sha256(payload).hexdigest()
        match = (calc_sha == m_body['payload_checksum'])
        
        total_records += m_body['record_count']
        total_bytes += len(payload)
        
        trunc_sha = f"{calc_sha[:16]}...{calc_sha[-8:]}"
        print(f"| `{s}` | `{m_body['run_id']}` | {m_body['record_count']} | {len(payload):,} | {match} | `{trunc_sha}` |")

    print(f"\nTotal Live Records Ingested to S3: {total_records}")
    print(f"Total Bronze Data Stored: {total_bytes:,} bytes ({total_bytes / (1024*1024):.2f} MB)")

if __name__ == '__main__':
    main()

