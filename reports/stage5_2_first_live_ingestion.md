# JobMarket Lakehouse — Stage 5.2: First Controlled Live AWS Ingestion & End-to-End Verification Report

**Role:** Senior AWS Data Engineer, Cloud Architect, DevOps Engineer, Security Engineer & FinOps Specialist  
**Execution Date:** 2026-11-02  
**Target AWS Region:** `us-east-1`  
**AWS Profile:** `jobmarket`  
**IAM Role (OIDC):** `arn:aws:iam::163362******:role/jobmarket-github-actions-pipeline-role`  
**S3 Target Bucket:** `jobmarket-lakehouse-dev-3ef1081d`  
**Glue Database:** `jobmarket_lakehouse`  
**Athena Workgroup:** `jobmarket_analytics`  
**GitHub Repository:** `taksh1507/jobmarket-lakehouse-starter` (PRIVATE)  
**Workflow Run ID:** `41411121962`  
**Phase 7 Execution Status:** **FAILED PRE-INGESTION (Cloud State Safely Preserved / Zero Corruption)**  

---

## 1. Executive Summary

On 2026-11-02, following explicit authorization from the project owner, the first controlled live AWS ingestion run (Stage 5.2 Phase 7) was dispatched via GitHub Actions workflow `manual_controlled_ingestion.yml` (Run ID: `41411121962`) targeting single source `arbeitnow` with a maximum limit of 20 records.

### Key Outcomes:
1. **OIDC Authentication: SUCCESSFUL.** The GitHub Actions workflow assumed role `arn:aws:iam::163362******:role/jobmarket-github-actions-pipeline-role` seamlessly via GitHub OIDC federation.
2. **Execution Result: FAILED PRE-INGESTION.** The job aborted in 33 seconds during Python CLI configuration initialization due to an `AttributeError` (`'Settings' object has no attribute 's3_bucket_name'`) in `pipeline_orchestrator.py:62`.
3. **AWS State Integrity: 100% UNTOUCHED.** Because the failure occurred prior to API fetching and storage writes, **zero S3 objects were written, zero Glue updates were committed, and zero Athena queries were executed**. The lakehouse remains in its pristine pre-run baseline state.
4. **Safety Compliance:** In strict adherence to operational directives, **no automatic retry was performed, and no AWS resources were modified**.

---

## 2. Phase 1: Mandatory Preflight Safety Audit

| Verification Item | Requirement | Verification Method | Status | Evidence / Notes |
| :--- | :--- | :--- | :--- | :--- |
| **Scheduled Pipeline** | Dry-run mode strictly enforced | Code inspection of `.github/workflows/scheduled_pipeline.yml` | **PASS** | `dry_run: true` hardcoded. Schedule cannot write to AWS. |
| **Controlled Manual Workflow** | Dual safety gates, bounded input, concurrency lock | Code inspection of `.github/workflows/manual_controlled_ingestion.yml` | **PASS** | Gate 1: `confirm_live_execution` (default false)<br>Gate 2: `dry_run` (default true)<br>Source locked to `arbeitnow`<br>Max records default: 20<br>Concurrency: `jobmarket-lakehouse-pipeline` |
| **Pre-Write Record Bounding** | Slice records *before* writing Bronze S3 | Unit test and code inspection of `src/jobmarket/ingestion/engine.py` | **PASS** | Bounding occurs prior to `self.storage.save_raw()`. Confirmed by `test_ingest_source_max_records`. |
| **Local Regression Suite** | 100% test pass rate | `python -m pytest tests/` | **PASS** | **93 passed** in 12.35s across all unit and integration tests. |
| **Static Query Verification** | 16/16 Athena SQL queries pass | `python scripts/test_athena_queries.py` | **PASS** | 16 passed, 0 failed on DuckDB parity engine. |
| **Infrastructure Drift** | Zero infrastructure changes | `terraform plan -detailed-exitcode` | **PASS** | `0 to add, 0 to change, 0 to destroy`. Clean state. |
| **Secret Leak Prevention** | Zero AWS keys / secrets in git | `python scripts/scan_secrets.py` | **PASS** | Clean scan across all repository files and staged diffs. |

---

## 3. Phase 2: AWS Baseline State vs. Post-Execution Audit

An audit of live AWS cloud resources was performed immediately following the failed workflow run to verify lakehouse integrity:

| Metric / Resource | Pre-Run Baseline | Post-Run State | Variance | Integrity Status |
| :--- | :--- | :--- | :--- | :--- |
| **S3 Total Objects** | `142` | `142` | `0` | **IDENTICAL (Unchanged)** |
| **S3 Total Storage Size** | `10,530,365 bytes` (~10.04 MB) | `10,530,365 bytes` (~10.04 MB) | `0 bytes` | **IDENTICAL (Unchanged)** |
| **Bronze `arbeitnow` Objects** | 1 payload (`cd257d15a26f`) | 1 payload (`cd257d15a26f`) | `0` | **NO ORPHANED BRONZE DATA** |
| **AWS Glue Tables** | 14 registered tables | 14 registered tables | `0` | **IDENTICAL (Unchanged)** |
| `silver_job_postings` Snapshot | `00003-1c3186e3-0be0-4769-8d86-bf4558006b56.metadata.json` | `00003-1c3186e3-0be0-4769-8d86-bf4558006b56.metadata.json` | `0` | **IMMUTABLE PRESERVED** |
| `silver_job_skills` Snapshot | `00002-ee419aa5-1f31-4c4c-834e-30d09229085f.metadata.json` | `00002-ee419aa5-1f31-4c4c-834e-30d09229085f.metadata.json` | `0` | **IMMUTABLE PRESERVED** |
| `silver_ingestion_runs` Snapshot | `00002-91c7b777-63c3-40e5-9356-e777e8911457.metadata.json` | `00002-91c7b777-63c3-40e5-9356-e777e8911457.metadata.json` | `0` | **IMMUTABLE PRESERVED** |
| `silver_data_quality` Snapshot | `00002-aa17b850-304a-426b-ac54-dde3fc834f92.metadata.json` | `00002-aa17b850-304a-426b-ac54-dde3fc834f92.metadata.json` | `0` | **IMMUTABLE PRESERVED** |
| **Gold Marts** | 10 registered marts | 10 registered marts | `0` | **IDENTICAL (Unchanged)** |

---

## 4. Phase 7: Live Execution Forensic Analysis

### 4.1 Workflow Dispatch Parameters
- **Workflow:** `.github/workflows/manual_controlled_ingestion.yml`
- **Run ID:** `41411121962`
- **Triggered By:** Authorized Dispatch (`gh workflow run`)
- **Inputs Supplied:**
  - `confirm_live_execution`: `true`
  - `dry_run`: `false`
  - `source`: `arbeitnow`
  - `max_records`: `20`

### 4.2 Step Execution Timeline
1. **`Set up job`**: SUCCESS (0s)
2. **`Check out repository`**: SUCCESS (2s)
3. **`Set up Python 3.11`**: SUCCESS (3s)
4. **`Install dependencies`**: SUCCESS (17s) — Installed `.[dev,analytics]`.
5. **`Safety Gate & Mode Evaluation`**: SUCCESS (0s) — Output `mode=LIVE`, `storage_type=s3`.
6. **`Configure AWS Credentials via OIDC`**: SUCCESS (2s) — Exchanged GitHub OIDC token for AWS credentials.
7. **`Verify Assumed Identity`**: SUCCESS (1s) — Verified caller identity:
   ```json
   {
       "UserId": "AROASLYT24V5J2XXXXXX:GitHubActions",
       "Account": "163362******",
       "Arn": "arn:aws:sts::163362******:assumed-role/jobmarket-github-actions-pipeline-role/GitHubActions"
   }
   ```
8. **`Execute Controlled Ingestion & Processing`**: **FAILED (exit code 1)** (1s).

### 4.3 Error Traceback
```python
=== Running Orchestrator (LIVE) ===
Traceback (most recent call last):
  File "<frozen runpy>", line 198, in _run_module_as_main
  File "<frozen runpy>", line 88, in _run_code
  File "/home/runner/work/jobmarket-lakehouse-starter/jobmarket-lakehouse-starter/src/jobmarket/cli.py", line 441, in <module>
    main()
  File "/home/runner/work/jobmarket-lakehouse-starter/jobmarket-lakehouse-starter/src/jobmarket/cli.py", line 416, in main
    exit_code = asyncio.run(run_orchestrate(
  File "/opt/hostedtoolcache/Python/3.11.17/x64/lib/python3.11/asyncio/runners.py", line 190, in run
    return runner.run(main)
  File "/opt/hostedtoolcache/Python/3.11.17/x64/lib/python3.11/asyncio/runners.py", line 118, in run
    return self._loop.run_until_complete(task)
  File "/opt/hostedtoolcache/Python/3.11.17/x64/lib/python3.11/asyncio/base_events.py", line 654, in run_until_complete
    return future.result()
  File "/home/runner/work/jobmarket-lakehouse-starter/jobmarket-lakehouse-starter/src/jobmarket/cli.py", line 301, in run_orchestrate
    orchestrator = PipelineOrchestrator(config=cfg)
  File "/home/runner/work/jobmarket-lakehouse-starter/jobmarket-lakehouse-starter/src/jobmarket/orchestration/pipeline_orchestrator.py", line 56, in __init__
    self.storage = self._init_storage()
  File "/home/runner/work/jobmarket-lakehouse-starter/jobmarket-lakehouse-starter/src/jobmarket/orchestration/pipeline_orchestrator.py", line 62, in _init_storage
    bucket_name=self.config.bucket_name or settings.s3_bucket_name,
  File "/opt/hostedtoolcache/Python/3.11.17/x64/lib/python3.11/site-packages/pydantic/main.py", line 1110, in __getattr__
    raise AttributeError(f'{type(self).__name__!r} object has no attribute {item!r}')
AttributeError: 'Settings' object has no attribute 's3_bucket_name'
```

---

## 5. Root Cause Analysis

1. **Configuration Property Discrepancy:**
   In `src/jobmarket/orchestration/pipeline_orchestrator.py:62`:
   ```python
   bucket_name=self.config.bucket_name or settings.s3_bucket_name
   ```
   The Pydantic settings model `Settings` (`src/jobmarket/config/settings.py`) defines `s3_lakehouse_bucket: Optional[str] = None` and individual tier buckets (`s3_bronze_bucket`, etc.), but does **not** declare an attribute named `s3_bucket_name`.
2. **Missing CLI `--bucket` Parameter in Workflow:**
   In `.github/workflows/manual_controlled_ingestion.yml`, line 99:
   ```yaml
   python -m jobmarket.cli orchestrate run \
     --sources ${{ github.event.inputs.source }} \
     --max-records ${{ github.event.inputs.max_records }} \
     --storage ${{ steps.gate.outputs.storage_type }} \
     ${{ steps.gate.outputs.dry_run_flag }}
   ```
   Because `--bucket` was omitted, `self.config.bucket_name` was `None`. The fallback to `settings.s3_bucket_name` was triggered and raised an unhandled `AttributeError`.
3. **Cloud State Immunity:**
   Because this failure occurred synchronously inside the `PipelineOrchestrator.__init__` constructor before any HTTP API requests or S3 clients were invoked:
   - Zero Arbeitnow API records were ingested.
   - Zero Bronze S3 objects were generated.
   - Zero Silver Iceberg commits were initiated.
   - No data corruption or snapshot divergence occurred.

---

## 6. FinOps Cost Assessment of Execution

| Operation | Incurred Volume | Incurred Cost |
| :--- | :--- | :--- |
| **S3 PUT / GET Requests** | 0 requests | \$0.00000 |
| **S3 Storage Growth** | 0 bytes | \$0.00000 |
| **Glue Catalog API Calls** | 0 requests | \$0.00000 |
| **Athena Queries Scanned** | 0 bytes | \$0.00000 |
| **GitHub Actions Runner** | 33 seconds (Free Tier) | \$0.00000 |
| **Total Incurred Cost** | — | **\$0.00000 USD** |

---

## 7. Proposed Recovery Plan (Awaiting Approval)

In adherence to Rule 8 ("If execution fails, do not retry automatically or modify AWS resources to repair it. Report the failure and proposed recovery"), the proposed remediation steps are documented below:

### Step 1: Code Remediation (Local Repository)
1. **Update `src/jobmarket/config/settings.py`**:
   Add `s3_bucket_name: str = "jobmarket-lakehouse-dev-3ef1081d"` to the `Settings` class so environment variables (`S3_BUCKET_NAME`) and direct settings calls resolve correctly.
2. **Harden `src/jobmarket/orchestration/pipeline_orchestrator.py`**:
   Update line 62 to defensively resolve the bucket name:
   ```python
   bucket_name=self.config.bucket_name or getattr(settings, "s3_bucket_name", None) or getattr(settings, "s3_lakehouse_bucket", None) or "jobmarket-lakehouse-dev-3ef1081d"
   ```
3. **Update `.github/workflows/manual_controlled_ingestion.yml`**:
   Explicitly pass `--bucket jobmarket-lakehouse-dev-3ef1081d` in the CLI execution step.

### Step 2: Verification Prior to Re-Run
1. Add an automated regression test in `tests/unit/test_orchestrator.py` verifying `PipelineOrchestrator._init_storage()` with `storage_type="s3"` and `bucket_name=None`.
2. Run full test suite (`pytest tests/`) to ensure all tests pass.
3. Commit and push the fix to `main`.

### Step 3: Execution Re-Authorization
Wait for explicit owner approval before re-running the workflow.

---

## 8. Final Status Summary

- **Phase 1 (Preflight Audit):** PASS
- **Phase 2 (Baseline Capture):** PASS
- **Phase 3 (IAM & Concurrency Review):** PASS
- **Phase 4 (DQ Guardrails):** PASS
- **Phase 5 (FinOps Guardrails):** PASS
- **Phase 6 (GO / NO-GO Assessment):** PASS
- **Phase 7 (Controlled Live Execution):** **FAILED (Config AttributeError; Cloud Baseline Untouched)**
- **Scheduled Ingestion Status:** **STRICTLY DRY-RUN ONLY**
- **JobCare AI Status:** **UNTOUCHED / UNMODIFIED**
