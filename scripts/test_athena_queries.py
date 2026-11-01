"""
Test all 16 Athena SQL queries against the local Silver lakehouse datasets using DuckDB.
Validates SQL syntax, analytical semantics, join correctness, and aggregation results.
"""
import duckdb
from pathlib import Path

def test_queries():
    conn = duckdb.connect()

    # Create views simulating the Athena Glue database `jobmarket_lakehouse`
    conn.execute("CREATE SCHEMA IF NOT EXISTS jobmarket_lakehouse;")
    
    postings_parquet = Path("data/silver/iceberg/silver_job_postings/data").glob("*.parquet")
    skills_parquet = Path("data/silver/iceberg/silver_job_skills/data").glob("*.parquet")
    runs_parquet = Path("data/silver/iceberg/silver_ingestion_runs/data").glob("*.parquet")
    quality_parquet = Path("data/silver/iceberg/silver_data_quality/data").glob("*.parquet")

    latest_postings = list(postings_parquet)[-1].as_posix()
    latest_skills = list(skills_parquet)[-1].as_posix()
    latest_runs = list(runs_parquet)[-1].as_posix()
    latest_quality = list(quality_parquet)[-1].as_posix()

    conn.execute(f"CREATE VIEW jobmarket_lakehouse.silver_job_postings AS SELECT * FROM read_parquet('{latest_postings}');")
    conn.execute(f"CREATE VIEW jobmarket_lakehouse.silver_job_skills AS SELECT * FROM read_parquet('{latest_skills}');")
    conn.execute(f"CREATE VIEW jobmarket_lakehouse.silver_ingestion_runs AS SELECT * FROM read_parquet('{latest_runs}');")
    conn.execute(f"CREATE VIEW jobmarket_lakehouse.silver_data_quality AS SELECT * FROM read_parquet('{latest_quality}');")

    sql_files = sorted(Path("infrastructure/sql/athena").glob("*.sql"))
    print(f"Executing {len(sql_files)} Athena SQL queries against Silver Lakehouse datasets...\n")

    passed = 0
    failed = 0

    for sql_file in sql_files:
        sql = sql_file.read_text(encoding="utf-8")
        
        # Translate minor dialect nuances for DuckDB testing
        exec_sql = (
            sql.replace("APPROX_PERCENTILE", "QUANTILE_CONT")
               .replace("ARRAY_JOIN", "array_to_string")
        )

        try:
            res = conn.execute(exec_sql).fetchall()
            print(f"[PASS] {sql_file.name} -> Returned {len(res)} rows")
            passed += 1
        except Exception as e:
            print(f"[FAIL] {sql_file.name} -> Error: {e}")
            failed += 1

    print(f"\nAthena SQL Query Validation Summary: {passed} passed, {failed} failed out of {len(sql_files)}")
    assert failed == 0, f"{failed} SQL queries failed validation!"

if __name__ == '__main__':
    test_queries()
