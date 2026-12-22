# Pipeline audit and implementation plan

Date: 2026-12-22. Base: `origin/main` (93d0cea) plus the two Silver/Gold fixes.
Method: code reading, the local test suite (332 passing at baseline) and offline
reproductions. No AWS calls were made.

## Implementation inventory (at baseline)

| Status | Item |
|---|---|
| Implemented and verified (tests) | Silver history read protection, gated Gold publication, Personio XML in Silver, Lever/Ashby names, read-only API, checksum-pinned S3 Gold sync |
| Implemented, not verified | Glue/Iceberg commits, S3 checkpoints, OIDC workflows, Terraform, deployment units |
| Partially implemented | Company boards (26 in `configs/live_boards.json`, used only by the live-refresh worker), pagination, record limits, CDC, reliability and quality metrics |
| Non-functional | Board sources in the orchestrator (no board passed), live scheduled runs (always dry-run) |
| Missing | Attempt log, quarantine storage, expiry detection, job history, cross-provider deduplication, extraction evaluation |
| Needs configuration or credentials | workable, recruitee, workday, rippling, bamboohr (board); teamtailor, adzuna, jooble, usajobs (key) |

## Prioritised issues and plan

| P | Issue | Fix |
|---|---|---|
| 1 | Orchestrator passes no board; 26 configured boards unused | One board file read by both pipelines, one shared collector |
| 1 | Record limits only apply to list/`data` payloads | Board, provider and run-wide limits in the collector, before Bronze |
| 1 | Content hash ignores employment type, workplace, long descriptions | One hash over all material fields |
| 1 | Local Silver write deletes the old snapshot before writing the new | Write, rename, then remove |
| 1 | Gold manifest upload failure is only a warning | Fail the run; validate contracts before writing |
| 2 | Cron can never run live | Explicit repository variable plus the existing secret |
| 2 | Quality score measures skills only and averages all history | Field-based score for the current run; quarantine |
| 2 | Every run recorded as SUCCESS; 100% defaults | Record failures; report unknown as unknown |
| 2 | Substring skill matching with ambiguous terms | Context rules, evidence, confidence, evaluation set |
| 3 | Dev server listens on all interfaces; workflow input injected into shell | Bind to localhost; pass inputs through env |

Later phases (not started here): new providers, new Gold marts and API
endpoints, cross-provider deduplication, expiry detection.

## Results (2026-12-22)

### Verification

| Check | Result |
|---|---|
| Backend tests | 383 passed (baseline 332) |
| Frontend | type check, 10 tests and build pass |
| `npm audit --omit=dev` | 0 vulnerabilities |
| `pip check` | no broken requirements (`pip-audit` is not installed, so no Python CVE scan) |
| Scheduled workflow guard | five input combinations run locally; not run on GitHub |
| Not run | browser end-to-end tests, any AWS or Glue path, a full live refresh |

### Providers, read-only check with a 40-job cap per board

| Source | Before (orchestrator) | Now |
|---|---|---|
| arbeitnow | works | 40 fetched |
| himalayas | works | 40 fetched, 28 unique (the feed repeats postings across pages) |
| remotive | works | 13 fetched |
| greenhouse | no board passed | 784 jobs, all 20 boards |
| lever | no board passed | 54 jobs: palantir 40, outreach 14; spotify empty; plaid, mistral, weave return 404 |

Configured by default: the three feeds, Greenhouse and Lever. Other providers
need a board or key added; see the inventory above.

### Skill extraction

| Set | Cases | Precision | Recall | F1 |
|---|---|---|---|---|
| Development set, old extractor | 30 | 0.80 | 0.80 | 0.80 |
| Development set, new extractor | 30 | 1.00 | 1.00 | 1.00 |
| Sentences written after the rules, new extractor | 14 | 0.82 | 0.47 | 0.60 |

The development set was used to write the rules. All sentences were written and
labelled by the implementer, not sampled from real postings. The main gap is
taxonomy coverage (Helm, Jenkins, Vue, Angular, Node.js, machine learning).

### Quality

The score is the share of five checks passed (employer, description, location or
workplace, URL, consistent values); quarantined items score zero. Missing skills
and salary are reported, not penalised. The live sample scored 100 on every
source, which shows the fields are present, not that their values are correct.

### Local load test (synthetic Arbeitnow records, one Windows laptop)

| Records | First load | Unchanged rerun |
|---|---|---|
| 1,000 | 1.7 s | 0.7 s |
| 10,000 | 3.0 s | 6.2 s |
| 100,000 | 41.9 s | 65.6 s |

Silver is rewritten in full each run and held in memory, which limits scale.

## Running it

```
python -m jobmarket.cli orchestrate run --max-records 100 --max-total-records 500
python -m jobmarket.cli orchestrate run --dry-run
```

The first command calls the public APIs and writes locally. `--boards <file>`
overrides `configs/live_boards.json`. Scheduled AWS runs need the secret
`SCHEDULED_LIVE_AUTHORIZED=true` and the repository variable
`SCHEDULED_MODE=live`. Do not set them without approving the cost.

The first run over existing data will report many updates: the change hash and
skill extraction both changed. Previous versions go to `silver_job_history`,
which a catalog sync would create as a new Glue table.

## Remaining work

New providers; new analytics marts and endpoints; cross-provider deduplication
and employer resolution; expiry detection; trend and spend monitoring; S3
publication is still per-object (consumers must pin the manifest versions);
Personio items carry no URL; Terraform and IAM were not re-reviewed.
