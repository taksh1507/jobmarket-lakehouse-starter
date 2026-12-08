# Web dashboard implementation report

This report describes the earlier cloud workspace. Current AWS reconciliation,
validation and publication blockers are recorded in the
[integration report](../reports/dashboard-integration.md) and
[Live Data](LIVE_DATA.md); those supersede earlier connection/test status below.

## Result

Implemented a React + TypeScript dashboard alongside the preserved Streamlit application. All twelve sidebar destinations resolve to styled, functional routes. The overview recreates the reference shell, compact five-KPI row, three analytics rows, line/area chart, skill bars, workplace donut, tables, geography and operational cards. It reads existing FastAPI analytics services through typed web composition endpoints. The sole change to an existing analytics calculation path fixes scalar/null serialization before array handling; the ingestion, lakehouse, Terraform and monitoring engine source remain unchanged.

The working tree contains the implementation for review. No commit, push, deployment or infrastructure mutation was performed.

## Verification results

| Check | Result |
| --- | --- |
| Frozen frontend installation (`npm ci`) | Passed |
| TypeScript + Vite production build | Passed |
| Vitest analytical formatting/export tests | **10 passed** |
| Playwright interaction/responsive/accessibility suite | **23 passed** |
| Included Axe scenarios | **4 passed**: light overview, settings, mobile, dark overview |
| Responsive rerun after final spacing refinement | **5 passed** |
| Existing and new Python tests, importlib mode | **283 passed, 10 failed**, 0 skipped/errors |
| API subset (included in Python total) | **49 passed** |
| Athena SQL checks using local DuckDB | **16 passed, 0 failed** |
| Pipeline dry run | `DRY_RUN_COMPLETED`, exit 0 |
| Production build browser smoke | Demo overview rendered, API connected, **0 runtime page errors** |
| Git whitespace check | Passed |

Browser checks exercised every route, reconciled overview values, chart metric selection, company/skill search, date scope, salary currency isolation, server search, CSV download, actual API explorer requests, persisted monitoring, theme persistence, explicit loading/empty/error states, keyboard shortcut, mobile drawer and five viewport sizes. Axe reported no violations for the selected WCAG A/AA rule sets in the tested scenarios; manual/screen-reader auditing of every interaction is not claimed.

The cloud AWS sentinel profile was unset only for the Python test subprocess so the repository's existing Moto tests could initialize. Verification used the existing tests without removing or weakening assertions.

### Diagnosed Python failures

Six existing cases require a live Greenhouse response and currently receive proxy HTTP 403:

- `tests/unit/test_cli.py::test_run_ingest_local_single_source`
- `tests/unit/test_cli.py::test_run_ingest_s3_mocked`
- `tests/unit/test_ingestion_engine.py::test_ingest_source_local`
- `tests/unit/test_ingestion_engine.py::test_ingest_source_s3_mocked`
- `tests/unit/test_ingestion_engine.py::test_source_failure_isolation`
- `tests/unit/test_ingestion_engine.py::test_ingest_source_max_records`

Four existing monitoring cases assume local production artifacts absent from the clean checkout:

- `tests/monitoring/test_collectors.py::test_gold_collector_offline`
- `tests/monitoring/test_collectors.py::test_checkpoint_collector_arbeitnow`
- `tests/monitoring/test_collectors.py::test_iceberg_collector_all_four_tables`
- `tests/monitoring/test_failure_modes.py::test_scenario_x_runs_without_aws_credentials`

No artifacts were fabricated to satisfy these assumptions. The operational UI correctly reflects missing Gold/Iceberg data as critical. The three company endpoint failures from onboarding are fixed and their existing tests pass.

## Visual comparison and screenshots

The supplied reference was reviewed visually against multiple rendered screenshots. The first browser capture exposed extra disclosure-row spacing and undersized labels. A second pass moved the visible demo disclosure into unused header space, refined typography, restored readable skill labels and corrected chart/table height constraints. A further pass added endpoint/segment labels and compacted the bottom tables. Final desktop checks found no clipped overview panels or page-level horizontal overflow.

At 1672 × 941, final measured application geometry includes:

| Element | Final implementation |
| --- | --- |
| Sidebar | 224px including border |
| Main content inset | 20px |
| KPI layout | Five columns, equal 101px border-box heights |
| KPI top | 87px below application origin |
| Analytics row 1 | Top 202px, height 216px; approximately 47% / 27% / 25% panels |
| Analytics row 2 | Top 431px, height 219px |
| Analytics row 3 | Top 663px, height 184px |
| Overview clipped panels | 0 |
| Page horizontal overflow | None |

The reference includes approximately 79px of browser chrome; application geometry is compared from the content origin, rather than adding a fake browser frame. The reference's sidebar proportions, row arrangement, pale KPI tints, blue/teal palette, navy waves, fine borders and dense tables are reproduced. Small differences in card heights, fonts and icon shapes remain. A **95% pixel-similarity score was not measured or established**: the supplied image was available for visual inspection, not as a local raster for a trustworthy image-diff calculation.

Intentional data-driven differences:

- The snapshot has 484 synthetic postings, explicitly labeled Demo Data, rather than the reference's illustrative millions.
- Hiring is the actual daily fixture series, not an invented cumulative curve.
- The top skills use the returned rankings, including Spark/Iceberg.
- Four workplace categories include the dataset's unspecified records; displayed percentages reconcile to 100.0%.
- International locations use a worldwide country map; no unsupported U.S. state allocation is invented.
- Salary ranges are average bounds, with separate medians/sample sizes and single-currency selection.
- Company growth, record-validation counts, historical uptime and p95 latency remain N/A where unsupported.
- Real persisted operational state can be critical; it is not changed to match the reference's green operational badge.

Screenshots:

- [Final production build, 1672 × 941](screenshots/overview-production.png)
- [Reference-sized development capture, 1672 × 941](screenshots/overview-1672.png)
- [1440 × 900](screenshots/overview-1440.png)
- [1920 × 1080](screenshots/overview-1920.png)
- [1024 × 768 tablet](screenshots/overview-1024.png)
- [390 × 844 mobile viewport, full-page capture](screenshots/overview-390.png)
- [First pass before refinements](screenshots/overview-first-pass.png)

## Performance evidence

A single local production-preview browser smoke observed DOMContentLoaded at 243ms and first contentful paint at 460ms. These are environment-specific observations, not Lighthouse scores or production latency guarantees. Build output has a roughly 371kB main JavaScript chunk and 539kB lazy overview/chart chunk (about 116kB and 167kB gzip respectively); detail-route code is separately lazy-loaded. Fonts are served locally. The web API bounds overview marginals to 100 rows and explorers paginate server-side, avoiding raw lakehouse records in browser state.

## Remaining limitations and next steps

The frontend is running and development/build workflows are verified. The full repository suite remains red for the ten diagnosed cases above. Live AWS access and live ingestion were not enabled or validated.

The Gold contracts cannot support historical company growth, dated cross-dimension filters, source-by-day hiring, skill combinations, salary percentiles/skill correlations, state-level geography, or elapsed-time SLA metrics. Those features need additional backend data contracts, not UI-only calculations. Current explorers expose supported fields and disclose unavailable analyses. Geography uses conservative mappings for known location labels; unknown locations are never guessed. Snapshot exports contain at most 100 rows per marginal; paginated explorers provide current-page CSV exports.

Monitoring exposes persisted evidence, not a live collector execution. A newer demo engine run may invalidate the legacy shared alert lifecycle table; the API suppresses that state until offline monitoring refreshes it. Browser validation used Chromium; Safari/Firefox and a complete manual accessibility review remain unrun. The frontend was not publicly deployed.

See [setup, architecture and deployment instructions](WEB_DASHBOARD.md).

## Changed-file list from the initial UI implementation
- `README.md`
- `api/main.py`
- `api/routes/dashboard.py`
- `api/schemas/dashboard.py`
- `api/services/analytics_service.py`
- `api/services/dashboard_service.py`
- `docs/WEB_DASHBOARD.md`
- `docs/WEB_DASHBOARD_IMPLEMENTATION.md`
- `docs/screenshots/overview-1024.png`
- `docs/screenshots/overview-1440.png`
- `docs/screenshots/overview-1672.png`
- `docs/screenshots/overview-1920.png`
- `docs/screenshots/overview-390.png`
- `docs/screenshots/overview-first-pass.png`
- `docs/screenshots/overview-production.png`
- `frontend/.env.example`
- `frontend/.gitignore`
- `frontend/e2e/accessibility.spec.ts`
- `frontend/e2e/dashboard.spec.ts`
- `frontend/index.html`
- `frontend/nginx.conf`
- `frontend/package-lock.json`
- `frontend/package.json`
- `frontend/playwright.config.ts`
- `frontend/public/logo.svg`
- `frontend/src/app/main.tsx`
- `frontend/src/charts/Charts.tsx`
- `frontend/src/components/Overview.tsx`
- `frontend/src/components/ui.tsx`
- `frontend/src/hooks/useDashboard.ts`
- `frontend/src/pages/DetailPage.tsx`
- `frontend/src/services/apiClient.ts`
- `frontend/src/styles/theme.css`
- `frontend/src/types/data.ts`
- `frontend/src/utils/format.test.ts`
- `frontend/src/utils/format.ts`
- `frontend/tsconfig.json`
- `frontend/vite.config.ts`
- `frontend/vitest.config.ts`
- `tests/api/test_web_dashboard.py`


Subsequent live-data connection work and the corrected existing-S3 workflow are documented in [Real Data Operation](LIVE_DATA.md). AWS authentication in this new workspace remains the external prerequisite.
