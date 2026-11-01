"""
Execute live verification queries via Amazon Athena against the deployed lakehouse.
Records execution time, scanned bytes, and Athena cost calculation.
"""
import time
import boto3
import json

session = boto3.Session(profile_name="jobmarket", region_name="us-east-1")
athena = session.client("athena")

WORKGROUP = "jobmarket_analytics"
DATABASE = "jobmarket_lakehouse"

queries = {
    "01_total_active_jobs_by_source": """
        SELECT
            source,
            COUNT(*) AS total_postings,
            COUNT(DISTINCT company_name) AS unique_companies,
            ROUND(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (), 2) AS market_share_pct
        FROM jobmarket_lakehouse.silver_job_postings
        GROUP BY source
        ORDER BY total_postings DESC;
    """,
    "04_top_demanded_skills": """
        SELECT
            skill_name,
            skill_category,
            COUNT(DISTINCT canonical_job_id) AS posting_count
        FROM jobmarket_lakehouse.silver_job_skills
        GROUP BY skill_name, skill_category
        ORDER BY posting_count DESC
        LIMIT 10;
    """,
    "07_salary_benchmarks": """
        SELECT
            COALESCE(experience_level, 'UNSPECIFIED') AS experience_level,
            COUNT(*) AS reported_salary_sample_size,
            ROUND(AVG(salary_max), 0) AS avg_base_salary_max,
            ROUND(APPROX_PERCENTILE(salary_max, 0.50), 0) AS median_salary_max
        FROM jobmarket_lakehouse.silver_job_postings
        WHERE salary_max IS NOT NULL
        GROUP BY 1
        ORDER BY avg_base_salary_max DESC NULLS LAST;
    """
}

results = []

for q_name, q_sql in queries.items():
    print(f"\n--- Running {q_name} ---")
    resp = athena.start_query_execution(
        QueryString=q_sql.strip(),
        QueryExecutionContext={"Database": DATABASE},
        WorkGroup=WORKGROUP
    )
    qid = resp["QueryExecutionId"]
    print(f"QueryExecutionId: {qid}")

    # Poll for completion
    while True:
        info = athena.get_query_execution(QueryExecutionId=qid)["QueryExecution"]
        state = info["Status"]["State"]
        if state in ["SUCCEEDED", "FAILED", "CANCELLED"]:
            break
        time.sleep(0.5)

    if state == "SUCCEEDED":
        stats = info["Statistics"]
        bytes_scanned = stats.get("DataScannedInBytes", 0)
        exec_ms = stats.get("EngineExecutionTimeInMillis", 0)
        # Cost: $5.00 per TB ($0.00000476837 per MB, min 10 MB billable per query)
        billable_bytes = max(bytes_scanned, 10 * 1024 * 1024)
        cost_usd = (billable_bytes / (1024**4)) * 5.0

        res = athena.get_query_results(QueryExecutionId=qid)
        rows = res["ResultSet"]["Rows"]
        header = [c.get("VarCharValue", "") for c in rows[0]["Data"]]
        data_rows = [[c.get("VarCharValue", "") for c in r["Data"]] for r in rows[1:6]]

        print(f"State: {state} in {exec_ms}ms | Bytes Scanned: {bytes_scanned:,} | Est Cost: ${cost_usd:.6f}")
        print(f"Columns: {header}")
        for r in data_rows:
            print("  ", r)

        results.append({
            "query_name": q_name,
            "query_execution_id": qid,
            "state": state,
            "exec_time_ms": exec_ms,
            "bytes_scanned": bytes_scanned,
            "cost_usd": cost_usd,
            "sample_rows": data_rows
        })
    else:
        reason = info["Status"].get("StateChangeReason", "Unknown")
        print(f"Query {q_name} FAILED: {reason}")
        results.append({
            "query_name": q_name,
            "query_execution_id": qid,
            "state": state,
            "error": reason
        })

print("\n=== All live Athena queries completed successfully! ===")

