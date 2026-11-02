# JobMarket Lakehouse — Incremental Ingestion, CDC & Job Lifecycle Design

**Document Version:** 1.0.0  
**Status:** Approved for Local Validation (Stage 5.7A)  
**Authors:** Principal Data Engineer & Apache Iceberg Specialist  
**Scope:** Architectural specification for deterministic Change Data Capture (CDC), content fingerprinting, job lifecycle state transitions, and per-source incremental watermarks.

---

## 1. Design Overview & Principles

The **JobMarket Lakehouse** collects recruitment postings from heterogeneous third-party job boards and applicant tracking systems (ATS). To maintain high data integrity, eliminate duplicates, track market evolution, and prevent runaway cloud storage costs, the pipeline implements **Deterministic Incremental Ingestion**.

### Core Invariants:
1. **Canonical Identity Stability:** Every job posting has an immutable, deterministic primary key: `canonical_job_id = f"{source}:{source_job_id}"`. It never mutates across updates or re-ingestion.
2. **Deterministic Content Fingerprinting:** Record content changes are detected using a normalized SHA-256 hash. Volatile ingestion metadata (`collected_at`, `run_id`, `ingestion_timestamp`) is strictly excluded.
3. **Conservative Lifecycle Classification:** An unobserved posting in a bounded batch (e.g. 20 records) is **never** assumed closed. Closures require authoritative provider signals or tombstones.
4. **Decoupled Logical vs. Physical Incrementalism:**
   - *Logical Incrementalism:* Identifying which incoming records are new (`INSERTED`), modified (`UPDATED`), or identical (`UNCHANGED`).
   - *Physical Incrementalism:* Storing records via partition-aware or row-level delta writes to minimize storage I/O.
5. **Fail-Closed Watermark Durability:** Checkpoints and high watermarks advance **only after** downstream Silver Iceberg commits are durably confirmed.

---

## 2. Canonical Identity & Content Fingerprinting

### 2.1 Canonical Primary Key Construction
$$\text{canonical\_job\_id} = \text{source} + \text{":"} + \text{source\_job\_id}$$
- `source`: Normalized lowercase provider slug (e.g., `arbeitnow`, `ashby`, `greenhouse`).
- `source_job_id`: Cleaned string identifier assigned by the provider (e.g., internal integer ID, UUID, or slug).

### 2.2 Deterministic Content Fingerprint (`compute_deterministic_content_hash`)
The content hash captures the semantic state of the job posting:

```python
hash_payload = {
    "title": title.strip().lower(),
    "company": company.strip().lower(),
    "description": description[:500].strip(),
    "location": location.strip().lower(),
    "country": country.strip().upper(),
    "employment_type": employment_type.strip().upper(),
    "workplace_type": workplace_type.strip().upper(),
    "seniority": seniority.strip().upper(),
    "salary_min": round(float(salary_min), 2) if salary_min is not None else None,
    "salary_max": round(float(salary_max), 2) if salary_max is not None else None,
    "salary_currency": currency.strip().upper(),
    "posting_status": posting_status.strip().upper(),
    "skills": sorted(list({s.strip().lower() for s in skills if s.strip()})),
}
content_hash = sha256(json.dumps(hash_payload, sort_keys=True).encode("utf-8")).hexdigest()
```

#### Key Normalization Rules:
- **Canonical Key Ordering:** Dictionary keys are strictly sorted before serialization.
- **Null & Type Uniformity:** `None` and missing keys serialize consistently; numeric salaries are rounded to 2 decimal places to eliminate IEEE floating-point representation jitter.
- **Skill Deduplication & Sorting:** Extracted skills are lowercased, deduplicated, and alphabetically sorted.
- **Volatile Metadata Exclusion:** Ingestion timestamps and runner IDs are excluded, ensuring repeated ingestion of identical job postings generates identical hashes.

---

## 3. Change Data Capture (CDC) State Machine

Every incoming record is evaluated against existing Silver Iceberg state using the following deterministic state machine:

```mermaid
stateDiagram-v2
    [*] --> EvaluatingRecord
    
    EvaluatingRecord --> INSERTED : canonical_job_id not in Silver
    EvaluatingRecord --> ProviderClosureCheck : canonical_job_id exists in Silver
    
    ProviderClosureCheck --> CLOSED : Provider explicitly marks inactive/closed
    ProviderClosureCheck --> ReopenCheck : Provider marks active
    
    ReopenCheck --> REOPENED : Previous status was CLOSED
    ReopenCheck --> ContentHashCheck : Previous status was ACTIVE / REOPENED
    
    ContentHashCheck --> UNCHANGED : incoming_hash == existing_hash
    ContentHashCheck --> TimestampCheck : incoming_hash != existing_hash
    
    TimestampCheck --> UPDATED : incoming.collected_at >= existing.collected_at
    TimestampCheck --> UNCHANGED : incoming.collected_at < existing.collected_at (Stale out-of-order)

    INSERTED --> [*]
    UPDATED --> [*]
    UNCHANGED --> [*]
    CLOSED --> [*]
    REOPENED --> [*]
```

### 3.1 Classification Semantics:
- **`INSERTED`:** Novel posting. Sets `first_seen_at = now`, `last_seen_at = now`, `posting_status = ACTIVE`.
- **`UNCHANGED`:** Existing posting with matching content hash. Updates `last_seen_at = now`. Zero attribute modifications; preserves historical `first_seen_at`.
- **`UPDATED`:** Existing posting with altered content hash and newer timestamp. Overlays updated fields while preserving `canonical_job_id` and `first_seen_at`.
- **`CLOSED`:** Authoritative provider signal confirming posting is no longer active (e.g. `status: "inactive"`). Sets `closed_at = now`.
- **`REOPENED`:** Previously closed job reappearing with active status. Sets `reopened_at = now`, `posting_status = REOPENED`.

---

## 4. Per-Source Incremental Watermarks & Checkpointing

To support efficient incremental ingestion and prevent duplicate re-fetching from source APIs, each provider adapter maintains an independent watermark checkpoint:

### 4.1 Checkpoint Data Schema (`SourceCheckpoint`)
```json
{
  "source": "arbeitnow",
  "last_successful_run_id": "run_1793618312_634cac",
  "last_successful_timestamp": "2026-11-02T11:18:58.484759Z",
  "provider_cursor": "page_2_token",
  "provider_update_watermark": "2026-11-02T10:45:00Z",
  "pagination_state": {
    "page": 2,
    "has_next": true
  },
  "last_processed_record_id": "arbeitnow:job_98471",
  "execution_status": "COMMITTED",
  "records_processed": 20,
  "checkpoint_schema_version": "1.0.0"
}
```

### 4.2 Durability Gate Invariants:
1. **Commit-Before-Advance:** Checkpoints are stored in temporary files (`.tmp`) and atomically renamed (`replace`) only **after** Silver Iceberg commits and Gold marts are durably written.
2. **Safe Bootstrap:** If a source checkpoint is missing or corrupted, the orchestrator bootstraps safely from the beginning or bounded latest batch without raising fatal exceptions.
3. **Idempotent Replay:** Re-executing an ingestion run from an existing watermark checkpoint is strictly idempotent. Repeated records are classified as `UNCHANGED` by the change detector, generating 0 duplicates.

---

## 5. Summary of Benefits

| Dimension | Previous Baseline (Stage 5.5) | Enhanced Architecture (Stage 5.7A) |
|---|---|---|
| **Content Hashing** | Partial description slice (200 chars) | Full semantic attributes normalized and hashed |
| **Change Classification** | Binary (Insert vs. Overlay) | 6-State CDC (Inserted, Updated, Unchanged, Closed, Reopened, Rejected) |
| **Job Lifecycle** | Static `ACTIVE` status | Full lifecycle tracking (`first_seen_at`, `last_seen_at`, `closed_at`, `reopened_at`) |
| **Checkpoint Granularity** | Global run-level report only | Per-source incremental watermarks with atomic durability gates |
| **Duplicate Prevention** | In-memory ID set | Deterministic CDC reconciliation + PyArrow/Iceberg OCC verification |
