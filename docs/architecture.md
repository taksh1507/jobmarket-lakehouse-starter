# JobMarket Lakehouse — Platform Architecture & Design

The **JobMarket Lakehouse** is an automated cloud data platform built following the **Medallion Architecture (Bronze -> Silver -> Gold)** using Apache Iceberg, AWS Cloud Infrastructure, and Python data engineering.

```
+-----------------------------------------------------------------------------------------------------------------------+
|                                              18 Recruitment API Sources                                               |
| [Greenhouse] [Lever] [Ashby] [SmartRecruiters] [Himalayas] [Remotive] [Arbeitnow] [Breezy] [Personio] [Workable] ...  |
+-----------------------------------------------------------------------------------------------------------------------+
                                                           |
                                                           v
+-----------------------------------------------------------------------------------------------------------------------+
|                                            Async API Ingestion Engine                                                 |
|               - Concurrency control (asyncio.Semaphore)  - Exponential backoff & jitter  - Rate limiting              |
|               - Source failure isolation                 - Secret-safe structured logs    - Board / Credential checks  |
+-----------------------------------------------------------------------------------------------------------------------+
                                                           |
                                                           v
+-----------------------------------------------------------------------------------------------------------------------+
|                                             BRONZE LAYER (Amazon S3)                                                  |
|                        Format: Immutable Raw Payloads (JSON / XML) with metadata & run_id                             |
|                        Path: s3://jobmarket-bronze-lakehouse/bronze/{source}/year={YYYY}/month={MM}/                  |
+-----------------------------------------------------------------------------------------------------------------------+
                                                           |
                                                           v
+-----------------------------------------------------------------------------------------------------------------------+
|                                        DATA NORMALIZATION & QUALITY ENGINE                                            |
|                        - Pydantic UnifiedJobPosting Schema      - HTML sanitization & NLP regex                      |
|                        - Workplace / Employment standardizer    - ISO-4217 Currency & ISO-3166 Country parser       |
|                        - Skill taxonomy extractor (30+ skills)  - DataQualityValidator (7 production rules)           |
+-----------------------------------------------------------------------------------------------------------------------+
                                                           |
                                                           v
+-----------------------------------------------------------------------------------------------------------------------+
|                                          SILVER LAYER (Apache Iceberg)                                                |
|                        Format: Standardized, deduplicated, validated Parquet records in Iceberg                       |
|                        Partitioning: (ingestion_date, source)                                                         |
|                        Catalog: AWS Glue Data Catalog (`jobmarket_lakehouse.silver_job_postings`)                      |
+-----------------------------------------------------------------------------------------------------------------------+
                                                           |
                                                           v
+-----------------------------------------------------------------------------------------------------------------------+
|                                           GOLD LAYER (Analytical Marts)                                               |
|                        - `gold_skill_demand`: Top technologies, demand %, salary benchmarks                           |
|                        - `gold_hiring_trends`: Daily hiring volume, company trends, remote vs onsite ratio           |
|                        - `gold_source_reliability`: Ingestion metrics, SLA tracking, Data Quality pass rates          |
+-----------------------------------------------------------------------------------------------------------------------+
                                                           |
                                                           v
+-----------------------------------------------------------------------------------------------------------------------+
|                                              CONSUMPTION & SERVING                                                    |
|                        - Amazon Athena: Serverless SQL interactive query engine                                       |
|                        - Streamlit Dashboard: Real-time job market intelligence UI                                    |
|                        - Apache Airflow: Automated scheduled ETL orchestration                                        |
+-----------------------------------------------------------------------------------------------------------------------+
```

---

## 1. Architectural Highlights

### Multi-Source Ingestion & Fault Isolation
Recruitment platforms use disparate protocols, rate limits, and schemas. The Ingestion Engine uses Python `asyncio` and `httpx` to query all providers concurrently while isolating errors at the adapter level. If one vendor encounters an outage, 429 throttling, or 404, remaining adapters proceed unaffected.

### Secret-Safe Logging
All HTTP URLs, authorization headers, and request traces pass through a secret-masking filter preventing credential leaks across logs or reports.

### Local-to-Cloud Storage Abstraction
The system utilizes a `StorageBackend` interface:
- **`LocalStorageBackend`**: Local filesystem execution for local developer iteration, testing, and continuous integration (`data/raw/`, `data/silver/`, `reports/`).
- **`S3StorageBackend`**: AWS S3 cloud storage for enterprise lakehouse deployments using standard IAM authentication (`jobmarket` profile in `us-east-1`), featuring:
  - Hive-partitioned Bronze payloads (`bronze/source=<src>/year=<YYYY>/month=<MM>/day=<DD>/run_id=<uuid>/payload.json`)
  - Standalone audit manifests with SHA-256 integrity hashes (`manifests/.../manifest.json`)
  - Immediate read-after-write verification on upload
  - Silver standardized JSON datasets (`silver/source=<src>/year=<YYYY>/month=<MM>/day=<DD>/...`)
  - Automatic exponential retry on transient connection failures

### Data Quality Rules Engine
Every batch undergoes strict rule validation before Silver promotion:
- `DQ-001`: Missing source identifiers
- `DQ-002`: Missing job titles
- `DQ-003`: Invalid or malformed job URLs
- `DQ-004`: Future/invalid timestamps
- `DQ-005`: Duplicate source job IDs within batch
- `DQ-006`: Salary inconsistencies (`salary_min < 0`, `salary_max < 0`, `salary_min > salary_max`)
- `DQ-007`: Non-standard currency codes

