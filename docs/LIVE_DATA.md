# Real-data dashboard operation

The API now defaults to `JOBMARKET_DATA_MODE=live`. It refuses a synthetic fallback. Demo mode remains an explicit browser setting or `mode=demo` request, always labeled. Do not interpret a working demo as evidence of live ingestion.

## Intended source: the existing AWS deployment

The user's existing AWS/PySpark pipeline is the source of truth. Reuse its S3 Gold output; do not rebuild the pipeline or start the optional public-provider collector for this deployment. The experimental collector was stopped, its startup instructions were replaced with the existing S3 workflow, and its provider-specific network additions were removed from the environment draft.

The repository documents the `jobmarket` AWS profile, `us-east-1` region and `jobmarket-lakehouse-dev-3ef1081d` bucket. This new workspace has no such profile, AWS credential files or injected AWS identity. That missing connection does not indicate a problem with the user's working deployment.

Once existing AWS authentication and S3 destination networking are available, run the existing read-only synchronizer:

```bash
.venv/bin/python scripts/sync_dashboard_gold.py --profile jobmarket --bucket jobmarket-lakehouse-dev-3ef1081d --region us-east-1
JOBMARKET_DATA_MODE=live .venv/bin/uvicorn api.main:app --host 127.0.0.1 --port 8010
# In a separate terminal, from frontend/:
npm run dev
```

Verify the actual S3-synced generation and counts through `/health/ready` and `/api/v1/dashboard`. Configure AWS access securely; never put credentials in source or chat. No real S3 generation has been read successfully in this workspace yet.

## Optional public-provider collector: earlier experiment

The real-data worker has been executed against Arbeitnow and Remotive. Both requests were blocked by the managed environment's enforced outbound policy (proxy HTTP 403). No real job generation has been published. The API therefore correctly returns HTTP 503 for live analytics, while `/health/live` and `/api/v1/live/status` remain available.

The provider-specific network additions have been removed from the draft because the existing AWS deployment will supply data. The optional worker needs separate provider access if it is explicitly used in another deployment; it does not perform AWS operations.

## Optional collector workflow (not the selected S3 workflow)

Use the existing isolated checkout, not an additional worktree. From its root, activate the installed Python environment. Start each long-running command in a separate terminal:

```bash
# Real public data producer. Defaults to a six-hour collection interval.
.venv/bin/python -m jobmarket.live.refresh

# Read-only API; watches for atomically promoted generation pointers.
JOBMARKET_DATA_MODE=live .venv/bin/uvicorn api.main:app --host 127.0.0.1 --port 8010

# React frontend
cd frontend
npm ci --cache /tmp/jobmarket-npm-cache
npm run dev
```

The frontend uses port 5173 and proxies to port 8010. Processes must restart after snapshot restoration. An existing `demo` preference continues to be explicit; select **Server configuration** in Settings to follow real generations. New browser preferences default to one-minute dashboard polling. Manual refresh only rereads API data; it never triggers provider requests or AWS operations.

The collector defaults to fetching every six hours, not a streaming feed. It uses the existing provider adapters: Arbeitnow's returned page and Remotive's existing `limit=10` request. A per-source processing cap defaults to 1,000 records. The API reports response/processed counts, pagination/truncation and the fetched endpoints. These are bounded public feeds, not complete market coverage or an assertion that every listing remains active.

To run one attempt, stop the worker you started, then run:

```bash
.venv/bin/python -m jobmarket.live.refresh --once
```

A file lock rejects simultaneous collectors with exit 2. A blocked/failed one-shot exits 1; a published generation exits 0. The running worker honors its saved next-attempt time on restart. When all requests are blocked by network policy, it retries after 15 minutes; otherwise the normal configured cadence applies. `--interval` and `--max-records` allow bounded operator configuration. Respect provider policies when changing cadence.

## Data path and promotion

1. Fetch HTTPS JSON with the existing adapters and TLS verification.
2. Archive original provider payload content and SHA-256 manifests under `.cache/jobmarket/bronze/{source}/{generation}/`.
3. Pass bounded actual responses into the existing `LakehouseETLPipeline` to normalize, deduplicate and write Silver/Iceberg artifacts and all ten Gold marts.
4. Retain genuine empty marts (for example no disclosed salaries) using declared Gold schemas, without inventing values. Missing salary bounds are nullable in the API and display N/A.
5. Enforce the existing per-source quality gate and validate all ten marts against the Silver count. Compute artifact checksums and provenance.
6. Publish the generation by atomically replacing `.cache/jobmarket/current.json`. All artifacts are built in a unique unpublished generation directory first; their stored metadata paths remain stable after promotion.
7. The API detects the changed pointer, validates and reloads the bundle, invalidates generation-scoped endpoint caches, and serves real data. Browser queries refresh independently.

A failed/empty source, partial fetch, failed quality gate or invalid generation cannot replace the last good pointer. After a successful run, subsequent failure is reported as DEGRADED and preserves the old collection timestamp. The UI exposes attempt/success timestamps, source errors, coverage, checksums and schedule. It never refreshes a collection timestamp just because a browser polls.

This worker builds current-feed snapshots rather than claiming to maintain a complete historical census. Raw archives and unpublished/committed generation directories are retained for diagnosis; a long-running deployment should configure retention separately. Existing manual AWS orchestration and ingestion code are preserved. Do not run a separate S3 cache synchronizer concurrently against the same pointer without coordinating the producer.

## Prove that data is real

```bash
curl --fail http://127.0.0.1:8010/api/v1/live/status
curl --fail http://127.0.0.1:8010/health/ready
curl --fail http://127.0.0.1:8010/api/v1/dashboard
```

Only claim live readiness after all of these checks succeed:

- Status is LIVE, both source requests succeeded, record counts are nonzero, and real fetch timestamps/checksums are recorded.
- Readiness validates all ten Gold datasets and identifies the promoted generation.
- Dashboard mode is `live_public`, not `demo`, and generation IDs match.
- Dashboard KPI totals reconcile with that generation's source/workplace/company marginals and Silver records. The location mart retains its existing top-25 scope and must not be treated as an exhaustive geographic count.
- Displayed employers/skills are traceable to the archived public responses; inspect raw payloads locally rather than exposing full provider responses in browser notifications.

`GET /api/v1/live/status` is authenticated using the existing API-key dependency and is available even when Gold data is unavailable. It reports a missed schedule as WORKER_STALE; a restored status file alone does not prove a worker process survived. Historical uptime/p95 metrics remain N/A and monitoring snapshots remain distinct from public-feed freshness.

## Verification evidence

The isolated transport tests execute the real Bronze–Silver–Gold projection **only in temporary directories with clearly synthetic test fixtures**. They test successful promotion, checksum integrity, empty salary schemas, network failures, partial failures, last-good retention, quality rejection, no-demo fallback and API pointer reload. Their passing result does not establish that the network-blocked providers were fetched in this environment.

Current checks:

- Full Python suite: **291 passed, 10 failed**. The ten failures remain six network-dependent Greenhouse cases and four missing-local-artifact monitoring cases.
- API/live focused checks: **57 passed**.
- Frontend unit tests: **10 passed**.
- Browser suite: **25 passed**, including explicit live-unavailable/no-demo-fallback and explicit demo recovery.
- TypeScript/Vite build: passed.
- Concurrent collector protection: verified; second worker rejected with exit 2.

Live feed success, real dashboard totals and sustained scheduled collection are **not yet verified** because outbound provider access is still blocked. [Blocked live state screenshot](screenshots/live-network-blocked.png).
