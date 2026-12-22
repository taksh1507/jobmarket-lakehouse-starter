"""Write the dashboard's API responses as files, so it can be hosted without a server."""
import argparse
import asyncio
import json
import os
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "src")]
os.environ["JOBMARKET_DATA_MODE"] = "live"

from fastapi.testclient import TestClient  # noqa: E402

from api.main import app  # noqa: E402
from dashboard.config import CACHE_DIR  # noqa: E402
from jobmarket.live.refresh import LiveRefresh  # noqa: E402

DATASETS = ("companies", "skills", "salaries", "locations", "sources", "quality")


def export(client, out: Path) -> None:
    def get(path: str) -> dict:
        response = client.get(path)
        response.raise_for_status()
        return response.json()

    def save(name: str, body) -> None:
        (out / name).write_text(json.dumps(body, separators=(",", ":")), encoding="utf-8")

    def records(dataset: str, currency: str) -> list:
        rows, offset = [], 0
        while True:
            body = get(f"/api/v1/dashboard/records/{dataset}?limit=100&offset={offset}&currency={currency}")
            rows += body["data"]
            if not body["meta"]["has_next"]:
                return rows
            offset += 100

    out.mkdir(parents=True, exist_ok=True)
    first = get("/api/v1/dashboard?currency=USD")
    for currency in sorted({"USD", *first["currencies"]}):
        save(f"dashboard-{currency}.json", get(f"/api/v1/dashboard?currency={currency}"))
        save(f"records-salaries-{currency}.json", records("salaries", currency))
    for dataset in DATASETS:
        if dataset != "salaries":
            save(f"records-{dataset}.json", records(dataset, "USD"))
    save("live-status.json", get("/api/v1/live/status"))
    save("monitoring.json", get("/api/v1/monitoring"))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "frontend" / "dist" / "data")
    parser.add_argument("--skip-refresh", action="store_true", help="Export the data already cached")
    args = parser.parse_args()
    if not args.skip_refresh:
        status = asyncio.run(LiveRefresh().refresh())
        print(status["state"], status.get("records"), status.get("message"))
        # Failing here leaves the previously published site in place
        if status["state"] != "LIVE":
            return 1
    with TestClient(app) as client:
        export(client, args.out)
    history = CACHE_DIR / "run_history.json"
    if history.exists():
        shutil.copy(history, args.out / "run_history.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
