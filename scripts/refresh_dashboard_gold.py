"""Read-only S3 cache worker. Never invokes ingestion or the public collector."""
import argparse
import json
import logging
import os
import time
from datetime import datetime, timezone
from pathlib import Path
from sync_dashboard_gold import sync_from_s3, sync_lock

log = logging.getLogger("dashboard.refresh")


def attempt(cache, sync, state, interval):
    """One testable attempt; errors retain last-success and the active pointer."""
    state = {**state, "last_attempt_at": datetime.now(timezone.utc).isoformat(),
             "interval_seconds": interval}
    try:
        result = sync()
        state.update(last_success_at=datetime.now(timezone.utc).isoformat(),
                     generation_id=result["generation_id"], last_error=None,
                     consecutive_failures=0, state="OK")
        delay = interval
    except Exception as error:
        log.exception("S3 synchronization failed; retaining last valid generation")
        failures = state.get("consecutive_failures", 0) + 1
        state.update(last_error=type(error).__name__, consecutive_failures=failures, state="DEGRADED")
        delay = min(interval, 5 * 2 ** min(failures - 1, 10))
    state["next_attempt_at"] = datetime.fromtimestamp(time.time() + delay, timezone.utc).isoformat()
    path = Path(cache) / "s3_refresh_status.json"
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(state, indent=2), encoding="utf-8")
    temporary.replace(path)
    return state, delay


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--interval", type=int, default=int(os.getenv("JOBMARKET_SYNC_INTERVAL_SECONDS", "300")))
    parser.add_argument("--profile", default=os.getenv("AWS_PROFILE", "jobmarket"))
    parser.add_argument("--bucket", default="jobmarket-lakehouse-dev-3ef1081d")
    parser.add_argument("--region", default="us-east-1")
    parser.add_argument("--cache-dir", default=".cache/jobmarket")
    parser.add_argument("--once", action="store_true")
    args = parser.parse_args()
    if args.interval < 5:
        parser.error("--interval must be at least 5 seconds")
    cache = Path(args.cache_dir)
    # Separate persistent OS lock prevents overlapping workers. One-shot syncs
    # also acquire the shared sync.lock inside sync_from_s3.
    with sync_lock(cache / "worker"):
        status = cache / "s3_refresh_status.json"
        state = json.loads(status.read_text()) if status.exists() else {}
        while True:
            state, delay = attempt(cache, lambda: sync_from_s3(args.bucket, args.profile, args.region, args.cache_dir), state, args.interval)
            if args.once:
                return 0 if state["state"] == "OK" else 1
            time.sleep(delay)


if __name__ == "__main__":
    raise SystemExit(main())
