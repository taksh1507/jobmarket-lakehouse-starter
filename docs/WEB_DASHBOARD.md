# Reference dashboard frontend

Current AWS connection, verification evidence and production preparation are in
[Live Data](LIVE_DATA.md), [Publication](PUBLICATION.md) and the
[integration report](../reports/dashboard-integration.md). Older cloud-workspace
test results below are historical; the local S3 connection is now verified.

Playwright now defaults to its installed browser; use `npx playwright install
chromium` or set `PLAYWRIGHT_CHROMIUM_EXECUTABLE` to installed Chrome.

The React frontend in `frontend/` reconstructs the supplied dashboard reference. It adds a separate web application and preserves the Streamlit app, the Bronze–Silver–Gold pipeline, and Stage 7 monitoring. The sidebar, header, five KPI cards, and three analytics rows use centralized CSS tokens and locally bundled Inter fonts. Lucide icons, Recharts, D3 geography, React Router, TanStack Query, and TanStack Table provide the interactive components. Custom CSS supplies the exact grid geometry without framework widget overrides.

## Run locally

For real public data and the live-mode default, follow [Real Data Operation](LIVE_DATA.md). The command below explicitly opts into the synthetic demonstration.

From the repository root (Python 3.11/3.12, Node 22.12+ or 24):

```bash
python -m venv .venv
.venv/bin/python -m pip install -e '.[dev,analytics,dashboard,api]'
JOBMARKET_DATA_MODE=demo .venv/bin/uvicorn api.main:app --host 127.0.0.1 --port 8010
```

In a second terminal:

```bash
cd frontend
npm ci
npm run dev
```

Use port 5173. In the managed environment, if the default npm cache is unwritable, use `npm ci --cache /tmp/jobmarket-npm-cache`. Existing checkouts are already isolated; no worktree is needed. Services must be restarted after restoring an environment snapshot.

Internal readiness checks:

```bash
curl --fail http://127.0.0.1:8010/health/ready
curl --fail 'http://127.0.0.1:8010/api/v1/dashboard?mode=demo'
curl --fail http://127.0.0.1:5173/overview
```

The original Streamlit entry point remains available:

```bash
JOBMARKET_DATA_MODE=demo .venv/bin/streamlit run dashboard/app.py
```

## Backend connection and authentication

Vite proxies `/api`, `/health`, `/docs`, `/redoc`, and `/openapi.json` to `http://127.0.0.1:8010`. This same-origin route preserves the existing restrictive FastAPI CORS policy. A different upstream can be configured with server-side `JOBMARKET_BACKEND_URL` in the frontend process or `frontend/.env.local`. `frontend/.env.example` documents the variables.

If `JOBMARKET_API_KEY` is enabled on the backend, set the same variable in the Vite server process; the proxy adds `X-API-Key`. It is never bundled into JavaScript or stored in browser preferences. Do not put keys in `VITE_*` variables. Production deployments must protect a credential-injecting proxy behind their own authenticated gateway. The avatar represents the local workspace, not a fabricated signed-in user.

`VITE_API_BASE_URL` defaults to empty, using the proxy. It can target another API origin only when the backend explicitly allows that origin. `VITE_API_TIMEOUT_MS` defaults to 15000. Requests are cancellable; TanStack Query caches by mode, dates, currency and page, retries safe reads, and invalidates on Refresh. List explorers use backend pagination and allowlisted sorting; header sorting applies to the loaded page, and the sort selector applies on the server. CSV exports label current-page versus snapshot scope.

## API composition

Existing `/api/v1/` endpoints remain compatible. New authenticated, read-only endpoints:

| Endpoint | Purpose |
| --- | --- |
| `GET /api/v1/dashboard` | Typed generation snapshot, KPIs, ten Gold marginals, validation and reporting dates |
| `GET /api/v1/dashboard/records/{dataset}` | Paged companies, skills, salaries, locations, sources or quality; filtering and allowlisted sorting |
| `GET /api/v1/monitoring` | Persisted local Stage 7 observations, alert lifecycles and snapshot history |

The dashboard endpoints accept `mode=demo` or `mode=local`; omitting mode respects the configured server generation. The snapshot supports `start_date`, `end_date`, and one `currency`. List queries support `limit` (1–100), `offset`, `sort`, and the filters supported by each existing analytics service.

The company endpoint's existing serializer now checks null values only for scalar fields before handling arrays. This fixes ambiguous NumPy truth-value errors without changing the underlying analytics.

## Data integrity and scope

- **Demo:** A visible amber **Demo Data · synthetic fixtures** label identifies all analytical fixtures. The web projection reconciles the existing synthetic marginals using deterministic integer allocation. Daily, company, workplace, location, seniority and source counts total 484; daily/company remote counts total 218. Skills overlap and are not additive. Original Streamlit fixtures are unchanged.
- **Local:** Reads the existing committed local/synced Gold loader and validation contracts. Explicit local mode returns HTTP 503 when data is missing or invalid; it never silently substitutes demo data. An explicitly selected demo remains available even when server data is unready.
- **Reporting period:** Defaults to the latest available hiring dates. Dates change daily hiring, velocity, weekly aggregation and hiring exports. Independent company, skill, workplace, salary and location marginals remain scoped to the full generation; date joins would be mathematically unsupported. The UI states that scope.
- **Previous periods:** Weekly hiring change requires two complete adjacent seven-day windows. Company growth and remote-share/quality deltas are N/A where history is absent. Job counts are labeled postings, not invented active vacancy counts.
- **Salary:** Each request and view uses exactly one currency. Average lower/upper annual bounds and the median are labeled separately, with sample sizes. No FX conversion, unsupported percentiles, Staff/Principal remapping, or skill-level compensation is invented.
- **Geography:** The source contains international cities, remote locations and undisclosed records, so the UI uses a world map. Only explicitly recognized location labels color countries. Worldwide/undisclosed/unrecognized entries remain unlocated; all original labels remain available in the location explorer. Country shares are not guessed from remote records. Scope selection is available on the geography page.
- **Source reliability:** Percentages are successful recorded runs divided by total runs, not elapsed-time uptime. Schedules are not inferred. Run counts and average ingestion duration remain available.
- **Quality:** Pass rate is passing evaluations / total evaluations; zero evaluations returns N/A. Records validated is N/A because that count is absent from this Gold contract. Warning percentages are the latest pipeline evaluation, not invented issue counts.
- **Monitoring:** Always reads real persisted local snapshots, even when analytics use demo fixtures. Snapshot timestamps and stale/unknown states remain visible. GET requests use SQLite read-only mode and never run collectors, modify alerts, or query AWS. Raw operational evidence and free-form messages are withheld. Historical platform uptime and API p95 stay N/A.
- **Shared alert-store limitation:** The existing monitoring engine shares one lifecycle table across offline and demo modes. If a newer demo run could have replaced lifecycle state, the API withholds alerts and explains how to refresh real local state. It does not present those synthetic alerts as production notifications.

To produce fresh local monitoring evidence, run `JOBMARKET_API_URL=http://127.0.0.1:8010 .venv/bin/python scripts/run_monitoring.py --mode offline`, then refresh the UI. Missing local Gold/Iceberg data correctly yields CRITICAL and a nonzero exit; that is not a frontend connectivity failure.

## Routes and interactions

Overview, hiring, skills, companies, salaries, geography, sources, quality, health, API, reports and settings all have real routes. Search finds available company, skill and location labels; the API does not contain raw jobs and the UI does not manufacture job-search results. Hiring supports daily/weekly buckets and date selection. Skill categories, company search, geographic scope and currency filters use available contracts. Unsupported skill combinations, historical skill/geographic trends and source-by-day filters are disclosed rather than simulated.

Notifications use persisted alerts or explicit empty/unavailable states. The API explorer makes real requests and copies request examples. Reports download CSV/JSON. Workspace theme, default date window, data mode, density and refresh preferences are saved in localStorage without secrets. The tablet/mobile sidebar has a focus trap, Escape handling and hidden-navigation focus isolation. Reduced motion is respected.

## Build and deployment

```bash
cd frontend
npm ci
npm run build
```

`dist/` contains the static production build. `npm run preview -- --port 4173` is a local build check, not a production server. Serve `dist/` with a web server supporting SPA fallback and same-origin API proxying; `frontend/nginx.conf` is an adaptable example. Configure TLS, your hostname and gateway authentication for the deployment. Keep the FastAPI process on its private interface and inject any API credential only on the server. API requests never originate AWS operations from the browser. No deployment or cloud infrastructure changes were made by this task.

## Verification

```bash
# Root: the suite includes live provider cases and local-data assumptions.
env -u AWS_PROFILE -u AWS_DEFAULT_PROFILE .venv/bin/python -m pytest -q --import-mode=importlib
.venv/bin/python scripts/test_athena_queries.py

# Frontend
cd frontend
npm run build
npm test
npm run test:e2e
```

`--import-mode=importlib` avoids the existing `tests/api`/`api` package-name collision. The cloud host injects a sentinel AWS profile; unsetting it **only for the test process** allows existing Moto mocks to initialize without a nonexistent named profile. No credentials are requested or installed.

Playwright expects both services to be running. It uses `/usr/bin/chromium` by default in this cloud environment. Elsewhere, install Playwright Chromium and set `PLAYWRIGHT_CHROMIUM_EXECUTABLE` to its executable. Tests cover all routes, data binding, search, date scope, currency isolation, downloads, API requests, notifications, settings, loading/error/empty states, keyboard controls and five viewport sizes. Axe scans cover the overview, settings, mobile and dark theme; these are automated checks, not a certification of complete WCAG compliance.

See [the implementation report](WEB_DASHBOARD_IMPLEMENTATION.md) for measured outcomes and visual comparison. Screenshots are in `docs/screenshots/`; the final reference-sized screenshot is [overview-1672.png](screenshots/overview-1672.png).
