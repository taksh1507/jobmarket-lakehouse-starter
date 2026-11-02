# JobMarket Lakehouse — Monitoring & Observability Architecture

**Document Version:** 1.0.0  
**Stage:** Stage 7 — Production-Structured Monitoring, Observability, Alerting, Data Freshness, Pipeline Health, Iceberg Integrity, API Readiness and FinOps Guardrails  
**Last Updated:** 2026-11-02  
**Status:** Approved & Implemented  

---

## 1. Executive Summary & Design Principles

The JobMarket Lakehouse Observability and Alerting System provides deterministic, lightweight, and comprehensive operational health monitoring across all layers of the Lakehouse platform. Designed with a **local-first, read-only** operational model, it monitors raw ingestion pipelines, Apache Iceberg Silver tables, Gold Parquet analytical marts, REST API services, interactive Streamlit dashboards, and cloud financial guardrails without incurring AWS cloud spend ($0.00 query spend) and without mutating any lakehouse state.

```
                    ┌───────────────────────────────────────────────┐
                    │          JobMarket Lakehouse Platform         │
                    └───────────────────────┬───────────────────────┘
                                            │
                ┌───────────────────────────┴───────────────────────────┐
                ▼                                                       ▼
    ┌───────────────────────┐                               ┌───────────────────────┐
    │  Data Plane Health    │                               │ Service & FinOps Ops  │
    │  * Ingestion Runs     │                               │  * FastAPI Readiness  │
    │  * Checkpoints (CDC)  │                               │  * Streamlit Health   │
    │  * Iceberg Silver     │                               │  * S3 Growth & Costs  │
    │  * Gold Mart Invariant│                               │  * Zero Paid Athena   │
    └───────────┬───────────┘                               └───────────┬───────────┘
                │                                                       │
                └───────────────────────────┬───────────────────────────┘
                                            ▼
                    ┌───────────────────────────────────────────────┐
                    │        Monitoring Engine & Registry           │
                    │        (Offline | Cloud-ReadOnly | Demo)      │
                    └───────────────────────┬───────────────────────┘
                                            │
                                ┌───────────┴───────────┐
                                ▼                       ▼
                    ┌───────────────────────┐   ┌───────────────────────┐
                    │ Rule Engine (20 Rules)│   │ SQLite State Store    │
                    │ Stable Fingerprinting │   │ Deduplication & Hist. │
                    └───────────┬───────────┘   └───────────┬───────────┘
                                │                           │
                                └───────────┬───────────────┘
                                            ▼
                    ┌───────────────────────────────────────────────┐
                    │          Delivery & Presentation              │
                    │  * CLI Runner (Console, JSON, CSV, Markdown)  │
                    │  * Streamlit Dashboard (Platform Health & Ops)│
                    └───────────────────────────────────────────────┘
```

### Core Design Principles

1. **Deterministic Rule Evaluation:** Every alert is generated through strictly defined mathematical and structural invariants. No probabilistic heuristics or noisy flappy thresholds.
2. **Stable Alert Fingerprinting:** Alerts compute an immutable fingerprint via `SHA256(rule_id:component:source:resource_id)[:16]`. Timestamps are explicitly omitted from the fingerprint so recurring failures increment the existing alert's occurrence counter rather than flooding the database with duplicates.
3. **Fail-Closed Disarmed Scheduling Awareness:** Scheduled live ingestion is permanently disarmed by policy (`ENABLE_SCHEDULED_INGESTION=false`). The freshness engine understands this operational posture and will not emit false CRITICAL alarms when data ages normally between manual authorizations.
4. **Zero Mutation & Zero Cost Guarantee:** The monitoring collectors execute read-only metadata inspections. Paid Athena queries are strictly prohibited ($0.00 spend). S3 objects are inventoried via metadata or cached run manifests without full-bucket scans.
5. **Multi-Mode Execution Architecture:**
   - **`offline` (Default):** Evaluates local manifests, checkpoints, DuckDB Silver metadata, and Gold Parquet datasets without requiring AWS network access.
   - **`cloud-readonly`:** Inspects remote AWS S3 and Glue catalog metadata via boto3 using the specified IAM profile without executing writes.
   - **`demo`:** Evaluates reproducible synthetic scenarios for demonstrations, offline testing, and continuous integration.

---

## 2. Monitored Subsystems & Health Domains

The monitoring system partitions platform observability into eight distinct subsystems:

| Subsystem | Scope & Invariants Evaluated | Typical Verification Path |
| :--- | :--- | :--- |
| **`pipeline`** | Latest run status, total processed records, CDC action accounting (inserts, updates, unchanged), data quality gate score ($\ge 75.0\%$), fail-closed workflow gates, concurrency exclusivity. | Local run reports (`reports/run_*.json`) & GitHub Actions workflows (`.github/workflows/scheduled_pipeline.yml`). |
| **`checkpoint`** | Schema version compatibility (`1.0.0`), commit transaction status (`COMMITTED`), monotonically increasing watermarks, future-dated watermark protection. | Ingestion checkpoints (`data/checkpoints/arbeitnow_checkpoint.json`). |
| **`iceberg`** | Silver table existence (4 tables), format-version 2 validation, valid `current-snapshot-id`, historical snapshot non-emptiness, row-count estimation guard. | Table metadata JSON (`warehouse/jobmarket_lakehouse/silver_*/metadata/*.metadata.json`). |
| **`gold`** | Committed generation manifest, presence of all 10 analytical Parquet datasets, non-empty row counts, non-negative numerical invariants, schedule-aware data freshness. | Gold mart storage (`data/gold/`, `data/gold_metadata.json`). |
| **`source`** | Upstream provider operational status across all 8 supported adapters (Arbeitnow, Ashby, Greenhouse, Himalayas, Remotive, Lever, SmartRecruiters, Breezy), distinguishing normal inactivity from failure. | Source health adapter registry & run history. |
| **`api`** | REST API service liveness (`/health/live`), readiness probe (`/health/ready`), response latency thresholds ($<250$ ms healthy, $<1000$ ms warning). | HTTP probe against local Uvicorn instance (`http://127.0.0.1:8000`). |
| **`dashboard`** | Streamlit UI availability, page router integrity, responsive session state. | HTTP probe against local Streamlit server (`http://127.0.0.1:8501/_stcore/health`). |
| **`finops`** | Enforcement of zero paid Athena queries, S3 storage growth anomaly detection ($>25\%$ and $>5$ MB growth), monthly infrastructure burn rate estimation ($<\$0.05$ USD/month). | Local query audit logs, S3 object inventory metadata. |

---

## 3. Alert Lifecycle, Deduplication & Severity Model

### State Machine Transitions

Alerts transition deterministically across four lifecycle states:

```
          [Condition Detected]
                   │
                   ▼
             ┌───────────┐      Severity Escalated
             │  ACTIVE   │ ◄──────────────────────────┐
             └─────┬─────┘                            │
                   │                                  │
      Operator     │           [Condition Cleared]    │
   Acknowledges    │                    │             │
                   ▼                    ▼             │
            ┌──────────────┐      ┌───────────┐       │
            │ ACKNOWLEDGED │      │ RESOLVED  │ ──────┘
            └──────┬───────┘      └───────────┘  Condition
                   │                    ▲        Reoccurs
                   │ [Condition Cleared]│
                   └────────────────────┘
```

1. **`ACTIVE`:** The condition violates a platform rule and has not been acknowledged. Repeated detections update `last_seen` and increment `occurrence_count`.
2. **`ACKNOWLEDGED`:** An operator has reviewed the alert. It remains suppressed from noisy notification channels unless its severity escalates (e.g. from `MEDIUM` to `CRITICAL`).
3. **`RESOLVED`:** When the monitoring engine runs and observes that the failure condition is no longer present, the alert automatically transitions to `RESOLVED` with a `resolution_timestamp`.
4. **`Reactivation`:** If a previously resolved condition recurs, the alert transitions back to `ACTIVE`, clears its `resolution_timestamp`, and resumes occurrence tracking.

### Severity Hierarchy

- **`CRITICAL`:** High-severity invariant breach requiring immediate operator intervention (e.g. uncommitted Gold generation, corrupt Iceberg metadata, unauthorized live ingestion run).
- **`HIGH`:** Functional impairment affecting data quality or service availability (e.g. pipeline execution failure, DQ contract failure $<75\%$).
- **`MEDIUM`:** Operational degradation or drift (e.g. high rejection rate $>25\%$, abnormal S3 storage growth).
- **`LOW`:** Informational warning or minor discrepancy (e.g. data aging with disarmed schedule, minor upstream provider latency).
- **`INFO`:** Diagnostic telemetric event or expected operational notice.

---

## 4. SQLite State Persistence Schema

The monitoring subsystem persists its state in a lightweight, thread-safe SQLite database (`data/monitoring/monitoring_state.db`):

```sql
CREATE TABLE IF NOT EXISTS alerts (
    alert_id TEXT PRIMARY KEY,
    rule_id TEXT NOT NULL,
    component TEXT NOT NULL,
    source TEXT,
    resource_id TEXT NOT NULL,
    severity TEXT NOT NULL,
    state TEXT NOT NULL,
    description TEXT NOT NULL,
    impact TEXT NOT NULL,
    recommended_action TEXT NOT NULL,
    evidence_json TEXT NOT NULL,
    first_seen TEXT NOT NULL,
    last_seen TEXT NOT NULL,
    occurrence_count INTEGER NOT NULL DEFAULT 1,
    resolution_timestamp TEXT,
    acknowledged_at TEXT,
    acknowledged_by TEXT
);

CREATE TABLE IF NOT EXISTS monitoring_snapshots (
    snapshot_id TEXT PRIMARY KEY,
    timestamp TEXT NOT NULL,
    mode TEXT NOT NULL,
    overall_status TEXT NOT NULL,
    summary_json TEXT NOT NULL,
    observations_json TEXT NOT NULL,
    alerts_json TEXT NOT NULL
);
```

---

## 5. Streamlit "Platform Health & Ops" Integration

The Streamlit interactive dashboard incorporates an operational page (`dashboard/pages/platform_health.py`):

1. **System Health Banner:** Displays real-time overall health status (`PASS`, `WARN`, `FAIL`) and total checks passed.
2. **Subsystem Operational Status Cards:** 8 metric cards displaying status rollups for each subsystem.
3. **Active Alerts Filter & Table:** Interactive severity filtering (`ALL`, `CRITICAL`, `HIGH`, `MEDIUM`, `LOW`) with alert ID, description, impact, recommended remediation, and occurrence counter.
4. **Observation Telemetry Table:** Complete listing of all executed checks, status indicators, and execution latencies.
5. **Local Report Exports:** Direct one-click download buttons for the current diagnostic snapshot in JSON and Markdown formats.

---

## 6. FinOps Safety & Zero Mutation Enforcement

The monitoring architecture enforces three non-negotiable security and FinOps rules:

1. **No Paid Athena Queries:** Monitoring collectors never call Athena `start_query_execution`. All verification is performed directly on Iceberg JSON metadata, Parquet footers via PyArrow, or local DuckDB.
2. **Read-Only AWS Client Execution:** When running in `--mode cloud-readonly`, AWS clients use read-only operations (`head_bucket`, `list_objects_v2` with prefixes, `get_table`). No `put_object`, `delete_object`, or `create_table` calls exist in the monitoring codebase.
3. **Credential Sanitization:** All generated diagnostic reports, console outputs, and exported artifacts automatically mask AWS Account IDs (e.g. `163362******`) and sanitize access keys.
