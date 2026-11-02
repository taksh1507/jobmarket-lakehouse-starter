# JobMarket Lakehouse — Apache Iceberg Table Maintenance & Optimization Strategy

**Document Version:** 1.0.0  
**Status:** Architecture Specification (Stage 5.7A)  
**Authors:** Principal Data Engineer & Apache Iceberg Specialist  
**Scope:** Table maintenance, small-file compaction, snapshot expiration, orphan file cleanup, and time-travel rollback for Apache Iceberg v2 tables.

---

## 1. Overview & Operational Problem

Every write to an Apache Iceberg table commits an immutable **snapshot** containing:
1. One or more **data files** (Parquet).
2. One or more **manifest files** (`.avro`) tracking data file statistics, partitions, and min/max metrics.
3. A **manifest list** (`snap-...avro`) referencing all active manifests.
4. A new **table metadata JSON** file (`0000X-...metadata.json`).

### Operational Challenges with Unmaintained Tables:
- **Snapshot Bloat:** Without snapshot expiration, older snapshots accumulate indefinitely, inflating Glue metadata sizes and S3 storage.
- **Small-File Problem:** Daily incremental runs committing small data batches (e.g. 20 records) can create dozens of small Parquet files, degrading Athena query scan efficiency.
- **Orphan Files:** Aborted commits or partial runs can leave unreferenced data files in S3 that continue incurring storage charges.

---

## 2. Table Maintenance Strategy

```mermaid
flowchart TD
    INGEST["Daily Ephemeral Ingestion<br/>(PyIceberg Overwrite / Append)"] --> SNAPSHOT["New Snapshot Committed<br/>(Version N+1)"]
    SNAPSHOT --> AUDIT{"Maintenance Trigger:<br/>Weekly Schedule or<br/>Snapshot Count > 14?"}
    
    AUDIT -- "YES" --> COMPACT["1. Compaction Phase (Bin-Packing)<br/>Merge small Parquet files into target 128 MB files"]
    COMPACT --> EXPIRE["2. Snapshot Expiration<br/>Retain last 7 snapshots / 14 days<br/>Mark unreferenced files for removal"]
    EXPIRE --> ORPHAN["3. Orphan File Removal<br/>Delete unreferenced files older than 3 days"]
    AUDIT -- "NO" --> STANDBY["Standby / Normal Querying"]
```

---

## 3. Maintenance Procedures

### 3.1 Snapshot Expiration
- **Policy:** Retain the latest **7 snapshots** or snapshots created within the last **14 days**.
- **PyIceberg / Spark Procedure:**
  ```python
  # PyIceberg Snapshot Expiration Procedure
  table.expire_snapshots(
      older_than_ms=int((datetime.now(timezone.utc) - timedelta(days=14)).timestamp() * 1000),
      retain_last=7
  )
  ```
- **Safety Invariant:** Never expire snapshots older than the active time-travel or auditing retention window required by analytics consumers.

### 3.2 Data File Compaction (Bin-Packing)
- **Problem:** Frequent small writes produce Parquet files under 1 MB. Optimal columnar query engines (Athena/Presto) perform best with Parquet files between 128 MB and 512 MB.
- **Compaction Strategy:**
  - For small lakehouse volumes (< 100,000 records), compacting all partitions into a single optimized Parquet file per partition yields sub-second query times.
  - In Spark / PyIceberg:
    ```sql
    CALL jobmarket_lakehouse.system.rewrite_data_files(
        table => 'silver_job_postings',
        strategy => 'binpack',
        options => map('target-file-size-bytes', '134217728') -- 128 MB
    );
    ```

### 3.3 Orphan File Removal
- **Definition:** Files residing in table storage directories that are not referenced by any valid Iceberg metadata manifest.
- **Safety Rule:** **Never delete files newer than 3 days** (to protect in-flight commits from concurrent runners).
- **Execution:**
  ```python
  # PyIceberg / Trino orphan file cleanup
  table.remove_orphan_files(older_than_ms=int((time.time() - 3 * 86400) * 1000))
  ```

---

## 4. Disaster Recovery & Snapshot Rollback

If a corrupt, malformed, or unauthorized batch is committed to a Silver Iceberg table, Iceberg allows instant, zero-copy rollback to any previous valid snapshot.

### Step-by-Step Rollback Procedure:
1. **Identify Target Snapshot ID:**
   ```bash
   aws glue get-table --database-name jobmarket_lakehouse --name silver_job_postings --profile jobmarket --query "Table.Parameters.metadata_location" --output text
   ```
   Read the snapshot history from metadata JSON to select the last known healthy snapshot ID (e.g. `9111488222164887744`).
2. **Execute Rollback:**
   ```python
   # PyIceberg rollback command
   table.manage_snapshots().set_current_snapshot(target_snapshot_id).commit()
   ```
3. **Re-synchronize Glue Catalog:**
   Ensure Glue table parameter `metadata_location` points to the new rollback metadata version.
4. **Recompile Gold Analytical Marts:**
   Run orchestrator in Gold-only mode to regenerate downstream Parquet marts from the restored Silver snapshot.

---

## 5. Production Constraints & Free-Tier FinOps

- **Ephemeral Execution:** Routine daily ingestion in GitHub Actions should **not** run compaction on every run; compaction should be scheduled as an independent weekly job.
- **S3 API Cost Optimization:** Running compaction or orphan file cleanup too frequently generates unnecessary `ListBucket` and `DeleteObject` requests. Running weekly keeps maintenance operations well within the AWS free tier.
