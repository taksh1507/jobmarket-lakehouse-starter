# Dashboard integration evidence — November 14, 2026

Branch: `integration/dashboard-real-aws`. Based on preserved local main
`9426f25`, fast-forward integrated requested dashboard commit
`8b1a357f00d6da3a4adfb6b4b8e50c0dcfa61e8a`. No merge conflict or local
uncommitted work was present. Ignored configuration and credentials were retained.
No AGENTS.md was found in the repository or checked parent directories.

## Verified real generation

Existing AWS `jobmarket` profile and `us-east-1` authenticated successfully.
Only STS and S3 read operations were used. S3 manifest and API both identify
`gold_gen_1793623841_682652`, created `2026-11-02T12:50:41.043543+00:00`.
Readiness: `s3_synced`, 10 datasets validated, valid/ready. Liveness: ok.
No cloud data was mutated; no new collector, Athena query or infrastructure ran.

| Reconciliation | Parquet | API |
| --- | ---: | ---: |
| Source postings | 484 | 484 |
| Company postings | 484 | 484 |
| Daily postings | 484 | 484 |
| Workplace postings | 484 | 484 |
| Seniority postings | 484 | 484 |
| Unique companies | 231 | 231 |
| Unique skills | 369 | 369 |
| Remote share | 26.03% | 26.03% |

Top 100 company and skill rankings match ordered Parquet values exactly.
Leading company: Ashby Employer, 74; leading skill: Go, 147. Display rounds
remote share to 26.0%. USD and EUR responses contain only the selected currency.
Generation is correctly STALE; download time does not reset freshness. Historical
company growth, platform uptime, p95 and validated-record counts stay N/A.
Location data is top-25, and skill mentions overlap; neither is an exhaustive
additive count. Company labels are exactly as stored, not inferred legal names.

See [machine-readable reconciliation](dashboard-real-reconciliation.json).
The verifier reads promoted Parquet and the actual API without AWS calls.

## Implementation

- Immutable unique cache directories, atomic pointer promotion and OS locks.
- Manifest sizes/counts, all ten schema/semantic contracts, pinned object
  versions and concurrent-change checks before promotion; checksum verification
  when provided. Failed candidates retain the last good generation.
- Serialized API pointer reloads and retries after invalid candidates, without
  restarting FastAPI; explicit live mode refuses demo fallback.
- Repeatable read-only worker: configurable polling, overlap prevention,
  bounded SDK retries, exponential failure backoff, server logs and safe API/UI
  last-success/error visibility. Local worker started with a 300-second interval.
  A second automatic poll succeeded at `2026-11-14T15:59:09.789676+00:00`,
  with no error and the same committed generation. This verifies repeated
  synchronization, not a new upstream data generation.
- Collector remains disabled. Its POSIX-only lock import is deferred until
  explicit collector startup so read-only status and isolated tests work on Windows.
- Narrow pipeline writer corrections: empty marts retain declared schemas;
  future manifests include SHA-256 and S3 version IDs. No analytical calculations
  changed, and the cloud pipeline was not executed.
- Real monitoring badge contrast and salary table overflow repaired. Vitest
  updated to 5.1.0; npm audit reports zero advisories.
- Existing CI updated for API dependencies and isolated browser checks.

## Validation

- Full Python suite via Gravitas runner: **313 passed, 0 failed, 0 skipped**;
  seven Starlette/httpx deprecation warnings. Command and output retained locally
  at `.cache/gravitas-python.txt`. Relevant focused checks also passed.
- New tests cover real Parquet transport/loader, download/schema/count/hash/
  manifest rejection, immutable re-sync, OS locking, retry/backoff, empty marts,
  and actual pointer reload/last-good retention in one running DataService.
- TypeScript/production build: passed. Frontend unit tests: **10 passed**.
- Clean installation from the updated frontend lockfile: passed; npm audit:
  **0 vulnerabilities**. Staged repository secret scan: **0 findings**.
- Complete Playwright suite with real S3 verification enabled: **26 passed**.
  Automated Axe checks cover demo overview/settings/mobile/dark and real S3
  desktop/tablet/mobile. Responsive checks include 390, 1024, 1440, 1672 and 1920.
  After the clean lockfile reinstall, the real-S3 browser smoke also passed.
- CI workflow YAML structure and staged diff whitespace checks: passed.
- API-to-Parquet reconciliation: PASS. Three real screenshots captured and
  visually inspected: [desktop](../docs/screenshots/s3-real-1672.png),
  [tablet](../docs/screenshots/s3-real-1024.png),
  [mobile](../docs/screenshots/s3-real-390.png).

Initial failures were investigated: missing old Python interpreter; blocked new
Arrow DLL; sandbox network/filesystem restrictions; six unit tests making live
Greenhouse requests; ambiguous browser selectors; a real contrast violation.
Unit HTTP/storage is now isolated with existing synthetic fixtures in temporary
directories, retaining assertions. No fixtures were placed into the real cache.
A browser rerun overlapped a controlled backend restart and was repeated with
stable services. A clean npm install initially encountered Vite's Windows file
lock and was repeated after stopping Vite. Final results supersede those attempts.

## Publication status and limits

[Publication instructions](../docs/PUBLICATION.md) include exact local startup,
production installation, systemd services, restart/logging, TLS/private viewer
authentication and same-origin SPA proxy templates. No push, merge, public
deployment, role creation or billable resource creation was performed.

Remaining publication decisions: choose an existing AWS host (recommended for
the persistent worker/cache), domain/certificate, viewer list or organization
gateway, and least-privilege server read role. Templates were prepared, not
installed. Linux systemd/nginx runtime, HTTPS handshake, production identity
and viewer authentication remain **unrun** until a target is selected. Remote
GitHub Actions, Firefox/Safari, and full manual WCAG review remain unrun.

The existing generation is stale. Sync does not ingest new records. Its legacy
manifest lacks hashes/version bindings, so a same-second concurrent legacy
overwrite cannot be cryptographically excluded; row/byte/version/ETag stability
checks and independent reconciliation protect the current read. Future normal
pipeline manifests gain exact artifact bindings. No cloud rewrite was used to
hide this limitation. Old cache generations are retained; production retention
needs an operator policy. The Windows Arrow workaround is local-only.

The exact integration file list is [dashboard-changed-files.txt](dashboard-changed-files.txt).
