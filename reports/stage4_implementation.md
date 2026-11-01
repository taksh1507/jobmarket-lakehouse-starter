# JobMarket Lakehouse — Stage 4.1: Implementation Details

**Project:** JobMarket Lakehouse  
**Author:** Senior AWS Data Engineer, Data Platform Architect & DevOps Engineer  
**Date:** November 2, 2026  

---

## 1. Overview of Implementation

Stage 4.1 introduces a modular orchestration and monitoring framework, integrated directly into the `jobmarket` package and CLI without altering existing Stage 1–3 functionality.

### File Manifest

```
jobmarket-lakehouse-starter/
├── src/jobmarket/
│   ├── orchestration/
│   │   ├── __init__.py                # Package exports
│   │   ├── models.py                  # State machine enums, run configs, telemetry schemas
│   │   ├── checkpoint.py              # Checkpoint persistence and partial failure recovery
│   │   └── pipeline_orchestrator.py   # Master 8-stage coordinator with backoff & gates
│   └── cli.py                         # [MODIFIED] Added 'orchestrate run' & 'status' subcommands
├── .github/
│   └── workflows/
│       ├── ci.yml                     # Multi-version Python unit test & dry-run matrix
│       ├── sql_validation.yml         # 16 Athena SQL queries validation via DuckDB
│       ├── terraform_checks.yml       # Terraform fmt -check & validate
│       ├── security_scan.yml          # Gitleaks secret scanning & pip-audit
│       └── scheduled_pipeline.yml     # Automated 06:00 UTC daily pipeline runner
├── tests/
│   └── unit/
│       └── test_orchestrator.py       # 5 comprehensive orchestration test cases
├── pyproject.toml                     # [MODIFIED] Added addopts = "--basetemp=.pytest_tmp"
└── reports/
    ├── stage4_architecture.md         # Architecture evaluation & Mermaid diagram
    ├── stage4_implementation.md       # Implementation guide & CLI reference
    ├── stage4_cost_estimate.md        # Comprehensive FinOps cost analysis
    └── stage4_test_results.md         # Execution evidence & regression verification
```

---

## 2. Orchestration Components (`jobmarket.orchestration`)

### 1. State Models (`models.py`)
Defines the state machine, stage lifecycles, and configuration options:
- **`PipelineStage` Enum:** `INGESTION`, `BRONZE_STORAGE`, `INPUT_VALIDATION`, `SILVER_TRANSFORMATION`, `DATA_QUALITY`, `GOLD_MARTS`, `CATALOG_SYNC`, `REPORTING`.
- **`StageStatus` Enum:** `PENDING`, `RUNNING`, `SUCCESS`, `SKIPPED`, `FAILED`.
- **`PipelineRunConfig`:** Carries runtime parameters including `run_id`, `sources`, `storage_type` (`local` or `s3`), `dry_run`, `timeout_seconds`, `max_retries`, `backoff_factor`, and `quality_score_threshold`.
- **`PipelineRunReport`:** Audit report containing per-stage durations, record counts, retry counters, error traces, and overall KPI metrics.

### 2. State Checkpointing (`checkpoint.py`)
- Automatically saves execution state after every stage completion to `data/checkpoints/checkpoint_<run_id>.json`.
- Implements `can_resume(run_id)` and `load_checkpoint(run_id)`.
- When resumed via `--resume <run_id>`, the orchestrator reads previously successful stages (e.g. Ingestion and Bronze) and resumes directly from the stage that failed or was interrupted, avoiding duplicate network calls and API rate limits.

### 3. Master Pipeline Orchestrator (`pipeline_orchestrator.py`)
Coordinates execution across 8 stages:
- **Ingestion Resilience:** Multi-source async collection with exponential backoff:
  $$\text{Backoff Delay} = \text{backoff\_factor}^{\text{attempt}} + \text{jitter}(0.1, 0.5)$$
- **Fault Isolation:** Failing sources are quarantined into `failed_sources` while healthy sources proceed.
- **Data Quality Gatekeeper:** Evaluates dataset quality against `quality_score_threshold` (default 75.0%). If the average quality score is below threshold, execution halts immediately and blocks Gold mart generation.
- **Dry-Run Mode:** Simulates the entire sequence, validates schemas, and generates audit reports with zero S3 or Glue mutations.

---

## 3. CLI Subcommand: `jobmarket orchestrate`

The CLI interface in `src/jobmarket/cli.py` has been expanded with two primary actions:

### `jobmarket orchestrate run`
Executes an end-to-end pipeline run:

```bash
# Execute dry-run simulation (zero cloud changes)
python -m jobmarket.cli orchestrate run --dry-run

# Execute live run with specific sources
python -m jobmarket.cli orchestrate run --sources greenhouse himalayas remotive --storage s3 --bucket jobmarket-lakehouse-dev-3ef1081d

# Resume a previous failed run from its checkpoint
python -m jobmarket.cli orchestrate run --resume run_1793557646_318166

# Run with custom quality threshold and timeout
python -m jobmarket.cli orchestrate run --threshold 80.0 --timeout 45.0 --max-retries 4
```

### `jobmarket orchestrate status`
Inspects pipeline execution history and status:

```bash
# List all recent pipeline checkpoints
python -m jobmarket.cli orchestrate status

# Inspect full JSON telemetry for a specific run
python -m jobmarket.cli orchestrate status --run-id run_1793557646_318166
```

---

## 4. GitHub Actions CI/CD Pipeline Suite

Five automated workflows were established in `.github/workflows/`:

1. **`ci.yml` (Continuous Integration):**
   - Matrix testing across Python 3.11 and 3.12.
   - Runs full 89-test Pytest regression suite.
   - Executes orchestrator dry-run test to verify CLI entrypoints.
2. **`sql_validation.yml` (SQL Query Suite):**
   - Automatically executes all 16 Amazon Athena Engine 3 queries in `infrastructure/sql/athena/` against local Silver datasets using DuckDB.
   - Triggers on any change to SQL queries or Spark schema definitions.
3. **`terraform_checks.yml` (Infrastructure as Code Validation):**
   - Runs `terraform fmt -check` to enforce formatting.
   - Runs `terraform init -backend=false` and `terraform validate` to ensure configuration syntax correctness.
4. **`security_scan.yml` (Security & Secret Auditing):**
   - Runs Gitleaks action across all commits to detect exposed credentials, tokens, or private keys.
   - Runs `pip-audit` to detect known vulnerabilities in Python dependencies.
5. **`scheduled_pipeline.yml` (Daily Automated Pipeline):**
   - Configured with a cron trigger for `0 6 * * *` (06:00 UTC daily).
   - Supports manual on-demand execution via `workflow_dispatch`.
   - Uploads audit reports and checkpoints as GitHub Actions artifacts retained for 14 days.

---

## 5. Machine-Readable Telemetry Schema

Every run generates a structured JSON report saved in `data/reports/pipeline_run_<run_id>.json`:

```json
{
  "run_id": "run_1793557891_294dd9",
  "status": "DRY_RUN_COMPLETED",
  "started_at": "2026-11-01T18:31:31.123456Z",
  "completed_at": "2026-11-01T18:31:31.129876Z",
  "config": {
    "run_id": "run_1793557891_294dd9",
    "sources": [],
    "storage_type": "local",
    "dry_run": true,
    "quality_score_threshold": 75.0
  },
  "stages": {
    "ingestion": {
      "stage": "ingestion",
      "status": "success",
      "duration_seconds": 0.002,
      "records_processed": 40
    },
    "silver_transformation": {
      "stage": "silver_transformation",
      "status": "success",
      "duration_seconds": 0.001,
      "records_processed": 40
    },
    "data_quality": {
      "stage": "data_quality",
      "status": "success",
      "duration_seconds": 0.001,
      "records_processed": 0
    },
    "gold_marts": {
      "stage": "gold_marts",
      "status": "success",
      "duration_seconds": 0.001,
      "records_processed": 10
    }
  },
  "metrics": {
    "total_sources_attempted": 8,
    "successful_sources": ["arbeitnow", "ashby", "greenhouse", "himalayas", "lever", "remotive", "smartrecruiters", "breezy"],
    "raw_records_count": 40,
    "valid_silver_records": 40,
    "overall_quality_score": 100.0,
    "quality_gate_passed": true,
    "gold_marts_created": ["gold_simulated_mart"],
    "total_duration_seconds": 0.006
  },
  "checkpoint_path": "data/checkpoints/checkpoint_run_1793557891_294dd9.json"
}
```

