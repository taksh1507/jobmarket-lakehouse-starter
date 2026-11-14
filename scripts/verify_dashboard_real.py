"""Reconcile a running API with the actual promoted Parquet generation (no AWS calls)."""
import argparse
import json
import sys
from pathlib import Path
import urllib.request
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from dashboard.data.loader import load_dashboard_data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://127.0.0.1:8010")
    parser.add_argument("--output", default="reports/dashboard-real-reconciliation.json")
    args = parser.parse_args()
    def get(path):
        with urllib.request.urlopen(args.url + path) as response:
            return json.load(response)
    bundle = load_dashboard_data("live")
    body = get("/api/v1/dashboard")
    ready = get("/health/ready")
    assert get("/health/live")["status"] == "ok"
    assert body["data_mode"] == ready["data_mode"] == bundle.cache_mode == "s3_synced"
    assert body["generation_id"] == ready["generation_id"] == bundle.manifest["generation_id"]
    assert bundle.validation_report.is_valid and ready["datasets_validated"] == 10
    total = body["overview"]["total_postings"]
    totals = {}
    for name, field in [("gold_source_posting_distribution", "total_postings"),
                        ("gold_company_hiring_volume", "total_postings"),
                        ("gold_daily_hiring_trends", "total_postings"),
                        ("gold_remote_vs_onsite", "job_count"),
                        ("gold_seniority_distribution", "job_count")]:
        totals[name] = int(bundle.get(name)[field].sum())
        assert totals[name] == total, (name, totals[name], total)
    for route, dataset, name, count in [("companies", "gold_company_hiring_volume", "company_name", "total_postings"),
                                       ("skills", "gold_skill_demand", "skill_name", "demand_count")]:
        expected = bundle.get(dataset).sort_values([count, name], ascending=[False, True])
        rows = body[route]
        assert [(r[name], r[count]) for r in rows] == list(expected[[name, count]].head(100).itertuples(index=False, name=None))
    assert body["generated_at"].replace("Z", "+00:00") == bundle.manifest["created_at"]
    for currency in body["currencies"]:
        assert all(r["currency"] == currency for r in get("/api/v1/dashboard?currency=" + currency)["salaries"])
    monitoring = get("/api/v1/monitoring")
    assert monitoring["platform_uptime"] is None and monitoring["api_p95_ms"] is None
    assert body["validation"]["records_validated"] is None
    report = {"generation_id": bundle.generation_id, "mode": bundle.cache_mode,
              "created_at": bundle.manifest["created_at"], "freshness": body["freshness_status"],
              "total_postings": total, "reconciled_totals": totals,
              "unique_companies": body["overview"]["unique_companies"],
              "unique_skills": body["overview"]["unique_skills"],
              "top_companies": body["companies"][:5], "top_skills": body["skills"][:5],
              "currencies": body["currencies"], "remote_percentage": body["overview"]["remote_percentage"],
              "dataset_rows": {k: len(v) for k, v in bundle.datasets.items()},
              "monitoring_available": monitoring["available"], "verdict": "PASS"}
    Path(args.output).write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(report, indent=2))
    print("VERDICT: PASS")


if __name__ == "__main__":
    main()
