"""
Bounded Validation Script for 14 Tables in AWS Athena & Glue Data Catalog.
Validates all 4 Silver Iceberg tables and 10 Gold Analytical tables.
Enforces Athena Workgroup 'jobmarket_analytics' with 1GB scan limit guardrails.
"""
import os
import sys
import time
import boto3

session = boto3.Session(profile_name="jobmarket", region_name="us-east-1")
athena = session.client("athena")

WORKGROUP = "jobmarket_analytics"
DATABASE = "jobmarket_lakehouse"

TABLES_TO_VALIDATE = [
    # 4 Silver Iceberg Tables
    ("silver_job_postings", "ICEBERG"),
    ("silver_job_skills", "ICEBERG"),
    ("silver_ingestion_runs", "ICEBERG"),
    ("silver_data_quality", "ICEBERG"),
    # 10 Gold Analytical Marts
    ("gold_company_hiring_volume", "PARQUET"),
    ("gold_daily_hiring_trends", "PARQUET"),
    ("gold_data_quality_trends", "PARQUET"),
    ("gold_location_distribution", "PARQUET"),
    ("gold_remote_vs_onsite", "PARQUET"),
    ("gold_salary_benchmarks", "PARQUET"),
    ("gold_seniority_distribution", "PARQUET"),
    ("gold_skill_demand", "PARQUET"),
    ("gold_source_posting_distribution", "PARQUET"),
    ("gold_source_reliability", "PARQUET"),
]


def run_table_validation():
    print(f"Starting bounded Athena validation for {len(TABLES_TO_VALIDATE)} tables...")
    print(f"WorkGroup: {WORKGROUP} (Max 1 GB scan limit)")
    print(f"Database: {DATABASE}\n")

    results = []
    total_scanned_bytes = 0

    for table_name, table_type in TABLES_TO_VALIDATE:
        query_sql = f"SELECT count(*) AS total_rows FROM {DATABASE}.{table_name};"
        print(f"Validating [{table_type}] {DATABASE}.{table_name} ...")

        try:
            resp = athena.start_query_execution(
                QueryString=query_sql,
                QueryExecutionContext={"Database": DATABASE},
                WorkGroup=WORKGROUP
            )
            qid = resp["QueryExecutionId"]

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
                total_scanned_bytes += bytes_scanned

                res = athena.get_query_results(QueryExecutionId=qid)
                rows = res["ResultSet"]["Rows"]
                count_val = rows[1]["Data"][0].get("VarCharValue", "0")

                print(f"  -> SUCCESS: {count_val} rows in {exec_ms}ms (Scanned: {bytes_scanned} bytes)")
                results.append({
                    "table": table_name,
                    "type": table_type,
                    "status": "SUCCEEDED",
                    "row_count": int(count_val),
                    "exec_ms": exec_ms,
                    "bytes_scanned": bytes_scanned
                })
            else:
                reason = info["Status"].get("StateChangeReason", "Unknown")
                print(f"  -> FAILED: {reason}")
                results.append({
                    "table": table_name,
                    "type": table_type,
                    "status": "FAILED",
                    "error": reason
                })

        except Exception as e:
            print(f"  -> ERROR: {e}")
            results.append({
                "table": table_name,
                "type": table_type,
                "status": "ERROR",
                "error": str(e)
            })

    print("\n=== Validation Summary ===")
    succeeded = sum(1 for r in results if r["status"] == "SUCCEEDED")
    failed = len(results) - succeeded
    est_cost = (max(total_scanned_bytes, 10 * 1024 * 1024 * len(results)) / (1024**4)) * 5.0
    print(f"Total Tables Checked: {len(results)}")
    print(f"Succeeded: {succeeded}/{len(results)}")
    print(f"Failed: {failed}/{len(results)}")
    print(f"Total Bytes Scanned: {total_scanned_bytes:,} bytes")
    print(f"Estimated Athena Cost: ${est_cost:.6f}")
    return results


if __name__ == "__main__":
    run_table_validation()

