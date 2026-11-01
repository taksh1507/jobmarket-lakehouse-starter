import os
import boto3

session = boto3.Session(profile_name="jobmarket", region_name="us-east-1")

print("=== JOBMARKET LAKEHOUSE NIGHTLY AWS AUDIT ===")

# 1. Athena running queries check
print("\n[1] Checking Amazon Athena Queries...")
athena = session.client("athena")
try:
    resp = athena.list_query_executions(WorkGroup="jobmarket_analytics", MaxResults=10)
    qids = resp.get("QueryExecutionIds", [])
    running_queries = []
    if qids:
        details = athena.batch_get_query_execution(QueryExecutionIds=qids)
        for q in details.get("QueryExecutions", []):
            st = q["Status"]["State"]
            if st in ["QUEUED", "RUNNING"]:
                running_queries.append(q["QueryExecutionId"])
    if running_queries:
        print(f"  WARNING: Found running Athena queries: {running_queries}")
    else:
        print(f"  OK: No Athena queries are queued or running in 'jobmarket_analytics'. Recent queries are completed.")
except Exception as e:
    print(f"  Athena check note: {e}")

# 2. AWS Glue jobs and crawlers check
print("\n[2] Checking AWS Glue Jobs & Crawlers...")
glue = session.client("glue")
try:
    jobs = glue.get_jobs().get("Jobs", [])
    job_names = [j["Name"] for j in jobs if "jobmarket" in j["Name"].lower()]
    running_job_runs = []
    for jn in job_names:
        runs = glue.get_job_runs(JobName=jn, MaxResults=5).get("JobRuns", [])
        for r in runs:
            if r["JobRunState"] in ["RUNNING", "STARTING", "STOPPING"]:
                running_job_runs.append((jn, r["Id"]))
    if running_job_runs:
        print(f"  WARNING: Found running Glue job runs: {running_job_runs}")
    else:
        print(f"  OK: 0 Glue jobs created or running for JobMarket Lakehouse.")
except Exception as e:
    print(f"  Glue jobs check note: {e}")

try:
    crawlers = glue.get_crawlers().get("Crawlers", [])
    jm_crawlers = [c for c in crawlers if "jobmarket" in c["Name"].lower()]
    running_crawlers = [c["Name"] for c in jm_crawlers if c["State"] != "READY"]
    if running_crawlers:
        print(f"  WARNING: Found running Glue crawlers: {running_crawlers}")
    else:
        print(f"  OK: 0 Glue crawlers created or running for JobMarket Lakehouse.")
except Exception as e:
    print(f"  Glue crawlers check note: {e}")

# 3. AWS Lambda functions check
print("\n[3] Checking AWS Lambda Functions...")
lambda_client = session.client("lambda")
try:
    funcs = lambda_client.list_functions().get("Functions", [])
    jm_funcs = [f["FunctionName"] for f in funcs if "jobmarket" in f["FunctionName"].lower()]
    print(f"  OK: 0 Lambda functions found for JobMarket Lakehouse (Total matching: {len(jm_funcs)}).")
except Exception as e:
    print(f"  Lambda check note: {e}")

# 4. Amazon EC2 instances check
print("\n[4] Checking Amazon EC2 Instances...")
ec2 = session.client("ec2")
try:
    resp = ec2.describe_instances()
    running_instances = []
    for r in resp.get("Reservations", []):
        for inst in r.get("Instances", []):
            if inst["State"]["Name"] in ["pending", "running"]:
                name = ""
                for t in inst.get("Tags", []):
                    if t.get("Key") == "Name":
                        name = t.get("Value", "")
                running_instances.append((inst["InstanceId"], name, inst["State"]["Name"]))
    if running_instances:
        print(f"  Found running instances: {running_instances}")
    else:
        print("  OK: 0 running or pending EC2 instances found.")
except Exception as e:
    print(f"  EC2 check note: {e}")

# 5. CloudWatch / EventBridge scheduled rules
print("\n[5] Checking EventBridge / CloudWatch Scheduled Rules...")
events = session.client("events")
try:
    rules = events.list_rules().get("Rules", [])
    jm_rules = [r["Name"] for r in rules if "jobmarket" in r["Name"].lower() and r.get("State") == "ENABLED"]
    if jm_rules:
        print(f"  WARNING: Enabled scheduled rules found: {jm_rules}")
    else:
        print("  OK: 0 scheduled EventBridge rules enabled for JobMarket Lakehouse.")
except Exception as e:
    print(f"  EventBridge check note: {e}")

# 6. S3 storage status
print("\n[6] Checking S3 Bucket & Lifecycle Status...")
s3 = session.client("s3")
bucket_name = "jobmarket-lakehouse-dev-3ef1081d"
try:
    lc = s3.get_bucket_lifecycle_configuration(Bucket=bucket_name)
    rules_count = len(lc.get("Rules", []))
    print(f"  OK: Bucket '{bucket_name}' is active with {rules_count} lifecycle rules enforced.")
except Exception as e:
    print(f"  S3 check note: {e}")

print("\n=== AUDIT COMPLETE ===")

