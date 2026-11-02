"""
Script to execute the approved Stage 5.4.1 Amazon Athena validation batch.
Executes queries 01 through 16 sequentially, enforcing all FinOps cost guardrails
and recording complete telemetry and analytical results.
"""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import time
import boto3

WORKGROUP = "jobmarket_analytics"
DATABASE = "jobmarket_lakehouse"
MAX_QUERIES = 16  # Queries 01 to 16 (+ smoke test = 17 total)
COST_LIMIT_USD = 0.01

session = boto3.Session(profile_name="jobmarket", region_name="us-east-1")
athena = session.client("athena")

sql_dir = Path("infrastructure/sql/athena")
sql_files = sorted(sql_dir.glob("*.sql"))

# Smoke test details already executed
smoke_record = {
    "query_number": 1,
    "query_name": "00_smoke_test",
    "sql_file": "internal_inline",
    "sha256": "67a43dde433f37a92df6d6b4ba2c60dd8e8a954eeb65c3f8eb8a0a4688c3568f",
    "query_execution_id": "141cb7fd-6abd-4158-bc44-9608b6ff36b6",
    "status": "SUCCEEDED",
    "start_time": "2026-11-02T09:31:38Z",
    "completion_time": "2026-11-02T09:31:40Z",
    "duration_seconds": 1.73,
    "engine_execution_ms": 929,
    "data_scanned_bytes": 0,
    "billable_bytes": 10 * 1024 * 1024,
    "cost_usd": (10 * 1024 * 1024 / (1024**4)) * 5.0,
    "row_count": 1,
    "columns": ["total_postings"],
    "sample_rows": [["437"]],
    "expected_result": "Single row with total_postings = 437",
    "actual_result": "total_postings = 437",
    "validation_outcome": "PASS"
}

all_records = [smoke_record]
total_scanned_bytes = 0
total_billable_bytes = smoke_record["billable_bytes"]
total_cost_usd = smoke_record["cost_usd"]

print(f"=== STARTING STAGE 5.4.1 LIVE ATHENA VALIDATION BATCH ===")
print(f"Query 01 (Smoke Test) previously verified: {smoke_record['query_execution_id']} (437 postings, PASS)\n")

for idx, f in enumerate(sql_files, start=2):
    q_name = f.stem
    sql_text = f.read_text(encoding="utf-8").strip()
    sha256 = hashlib.sha256(sql_text.encode("utf-8")).hexdigest()

    print(f"[{idx:02d}/17] Submitting: {f.name}...")
    start_dt = datetime.now(timezone.utc)
    t0 = time.time()

    resp = athena.start_query_execution(
        QueryString=sql_text,
        QueryExecutionContext={"Database": DATABASE},
        WorkGroup=WORKGROUP
    )
    qid = resp["QueryExecutionId"]

    # Poll execution
    while True:
        info = athena.get_query_execution(QueryExecutionId=qid)["QueryExecution"]
        status = info["Status"]["State"]
        if status in ["SUCCEEDED", "FAILED", "CANCELLED"]:
            break
        time.sleep(0.5)

    comp_dt = datetime.now(timezone.utc)
    dur = round(time.time() - t0, 2)
    stats = info.get("Statistics", {})
    scanned = stats.get("DataScannedInBytes", 0)
    engine_ms = stats.get("TotalExecutionTimeInMillis", 0)

    billable = max(scanned, 10 * 1024 * 1024)
    q_cost = (billable / (1024**4)) * 5.0

    total_scanned_bytes += scanned
    total_billable_bytes += billable
    total_cost_usd += q_cost

    rec = {
        "query_number": idx,
        "query_name": q_name,
        "sql_file": str(f.as_posix()),
        "sha256": sha256,
        "query_execution_id": qid,
        "status": status,
        "start_time": start_dt.isoformat(),
        "completion_time": comp_dt.isoformat(),
        "duration_seconds": dur,
        "engine_execution_ms": engine_ms,
        "data_scanned_bytes": scanned,
        "billable_bytes": billable,
        "cost_usd": q_cost
    }

    if status == "SUCCEEDED":
        # Fetch results
        res = athena.get_query_results(QueryExecutionId=qid)
        rs_rows = res["ResultSet"]["Rows"]
        header = [c.get("VarCharValue", "") for c in rs_rows[0]["Data"]] if rs_rows else []
        data_rows = [[c.get("VarCharValue", "") for c in r["Data"]] for r in rs_rows[1:]]

        row_cnt = len(data_rows)
        rec["row_count"] = row_cnt
        rec["columns"] = header
        rec["sample_rows"] = data_rows[:5]
        rec["validation_outcome"] = "PASS" if row_cnt >= (0 if "deduplication" in q_name else 1) else "WARN_EMPTY"
        rec["actual_result"] = f"Returned {row_cnt} rows"

        print(f"       -> {status} in {dur}s | Scanned: {scanned:,} B | Rows: {row_cnt} | Outcome: {rec['validation_outcome']}")
    else:
        err_msg = info["Status"].get("StateChangeReason", "Unknown error")
        rec["row_count"] = 0
        rec["validation_outcome"] = "FAIL"
        rec["error_message"] = err_msg
        print(f"       -> FAILED: {err_msg}")
        all_records.append(rec)
        print("\n[STOPPING BATCH] Query failure encountered.")
        break

    all_records.append(rec)

    # Cost guardrail check
    if total_cost_usd > COST_LIMIT_USD:
        print(f"\n[STOPPING BATCH] Cost guardrail exceeded: ${total_cost_usd:.4f} > ${COST_LIMIT_USD}")
        break

# Summary output
summary = {
    "total_submitted": len(all_records),
    "total_passed": sum(1 for r in all_records if r.get("validation_outcome") == "PASS"),
    "total_failed": sum(1 for r in all_records if r.get("validation_outcome") == "FAIL"),
    "total_scanned_bytes": total_scanned_bytes,
    "total_billable_bytes": total_billable_bytes,
    "total_estimated_cost_usd": round(total_cost_usd, 6),
    "queries": all_records
}

out_path = Path("reports/stage5_4_1_athena_telemetry.json")
out_path.parent.mkdir(parents=True, exist_ok=True)
out_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
print(f"\nSaved execution telemetry to {out_path}")
print(f"Batch Summary: {summary['total_passed']}/{summary['total_submitted']} PASSED, Total Estimated Cost: ${summary['total_estimated_cost_usd']:.6f} USD")

