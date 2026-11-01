# JobMarket Lakehouse — Stage 3 Data & Repository Audit Report

**Date:** 2026-11-01  
**Auditor:** Senior AWS Data Engineer & Iceberg Architect  
**Target Environment:** Local PySpark + AWS Cloud Preparation  
**Baseline Verified:** S3 Bucket `jobmarket-lakehouse-dev-3ef1081d` in `us-east-1`  
**Automated Tests:** 62 passed in 33.90s  

---

## 1. Executive Summary

Prior to constructing the PySpark and Apache Iceberg transformation pipelines for Stage 3, an end-to-end audit was conducted across the Stage 2 deployment artifacts, AWS S3 storage buckets, Bronze raw payloads, Silver normalized JSON datasets, and cryptographic manifests.

Key audit findings:
1. **Repository Health & Baseline:** All 62 unit and integration tests are passing. S3 bucket `jobmarket-lakehouse-dev-3ef1081d` is live, private, encrypted with SSE-S3 (`AES256`), and enforces TLS-only access.
2. **Multi-Source Bronze Payloads:** All 8 verified working providers (`greenhouse`, `lever`, `ashby`, `smartrecruiters`, `breezy`, `himalayas`, `remotive`, `arbeitnow`) have valid JSON payloads and corresponding `.json` manifests in `s3://jobmarket-lakehouse-dev-3ef1081d/manifests/`. Checksums match with 100% cryptographic integrity.
3. **Ingested Record Volume:** A total of 456 JSON records exist across Silver storage snapshots, representing **437 distinct job postings** and **19 duplicate postings** resulting from re-ingestion of the `greenhouse` board across two execution runs (`f607679667bc` single-source run and `ffe291dea79a` batch run).
4. **Idempotency & Lakehouse Design Driver:** The existence of these 19 duplicate records across runs proves the necessity of Apache Iceberg's ACID upsert / MERGE INTO capabilities in Stage 3 to maintain idempotent, deduplicated Silver tables.
5. **Schema & Field Completeness:** While core identity fields (`source`, `source_job_id`, `company_name`, `job_title`, `job_url`) have 100% completeness, salary compensation is sparse (22.37% populated) and country codes are frequently omitted by ATS boards (97.37% null), requiring strict FinOps and analytical guards against skewed aggregations.

---

## 2. Multi-Source Ingestion & Manifest Audit

| Source Provider | Category | Run ID | Live Records | Bronze S3 Payload Size | Manifest Checksum Status | Checksum (SHA-256) |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `greenhouse` | ATS Board | `ffe291dea79a` | 19 | 205,353 bytes | **PASS** | `80bc35a4ff4210b1...49b4cb61` |
| `lever` | ATS Board | `6324634b334e` | 10 | 86,178 bytes | **PASS** | `35e4835d194d84a5...02adac4f` |
| `ashby` | ATS Board | `7af308f579ff` | 74 | 2,289,180 bytes | **PASS** | `6abb013958c5d44c...79349df8` |
| `smartrecruiters` | ATS Board | `ede9a702c1fa` | 2 | 5,223 bytes | **PASS** | `38ba00e962b39071...1573f2b1` |
| `breezy` | ATS Board | `2a4c8db04a38` | 1 | 992 bytes | **PASS** | `44b6ba6a61c91c5b...af4748d8` |
| `himalayas` | Remote Board | `acd9cac19846` | 19 | 130,913 bytes | **PASS** | `e1b4e1a144a9182f...42bf2995` |
| `remotive` | Remote Board | `ea32f2af8caf` | 12 | 174,136 bytes | **PASS** | `3534164285348b21...8bb41e40` |
| `arbeitnow` | Job Board | `cd257d15a26f` | 300 | 2,388,281 bytes | **PASS** | `09f230527a256d39...f54a32cd` |
| **Stage 2 Total** | - | - | **437 Unique (456 Stored)** | **5,280,256 bytes (5.04 MB)** | **100% Match** | - |

---

## 3. Silver Dataset Completeness & Field Analysis

Audit of all 456 Silver JSON items in S3 against the `UnifiedJobPosting` schema:

### 3.1 Field Nullability & Missing Value Rates

| Field Name | Type in Schema | Missing Count | Missing % | Audit Assessment & Action |
| :--- | :--- | :--- | :--- | :--- |
| `source` | `str` | 0 | 0.00% | Primary partition key; 100% present. |
| `source_job_id` | `str` | 0 | 0.00% | Critical identity key; 100% present. |
| `company_name` | `str` | 0 | 0.00% | 100% present. Derived from board slug where omitted in payload. |
| `job_title` | `str` | 0 | 0.00% | 100% present. Cleaned string. |
| `job_description` | `str` (HTML/Text) | 5 | 1.10% | 5 postings contain empty body text; valid nullable field. |
| `location` | `str` | 12 | 2.63% | Missing in select remote postings; default to 'Remote' or 'Unspecified'. |
| `country` | `str` (ISO-2) | 444 | 97.37% | Public job boards rarely supply 2-letter country codes in raw feed. |
| `employment_type`| `EmploymentType` | 102 | 22.37% | Inferred where possible (FULL_TIME, CONTRACT); nullable. |
| `workplace_type` | `WorkplaceType` | 0 | 0.00% | Categorized: REMOTE (141), UNSPECIFIED (295), ON_SITE (16), HYBRID (4). |
| `salary_min` | `float` | 354 | 77.63% | Sparsely populated (common across recruitment APIs). |
| `salary_max` | `float` | 354 | 77.63% | Sparsely populated; must be excluded from average calculations. |
| `salary_currency`| `str` (ISO-3) | 342 | 75.00% | Populated when salary is given: USD (92), EUR (1), None (9). |
| `required_skills`| `List[str]` | 30 | 6.58% | Successfully extracted in 93.42% of postings via regex taxonomy. |
| `experience_level`| `ExperienceLevel`| 79 | 17.32% | Inferred from title keywords (SENIOR, LEAD, ENTRY, MID, EXECUTIVE). |
| `posted_at` | `datetime` (UTC) | 0 | 0.00% | Non-null in audited datasets; all adhere to ISO 8601 UTC. |
| `collected_at` | `datetime` (UTC) | 0 | 0.00% | Non-null ingestion timestamp; preserves ingestion lineage. |
| `job_url` | `str` | 0 | 0.00% | 100% present; points to posting link. |

---

## 4. Duplicate Records & Idempotency Analysis

A key finding of this audit is the detection of **19 duplicate records**:
- **Source:** `greenhouse`
- **Duplicate Keys:** `greenhouse:8126988`, `greenhouse:8279752`, `greenhouse:8234044`, `greenhouse:8168227`, `greenhouse:6180015`, `greenhouse:8233584`, `greenhouse:8280039`, `greenhouse:8168281`, `greenhouse:8220443`, `greenhouse:8211770`, etc.
- **Root Cause:** Run `f607679667bc` (single source verification) and run `ffe291dea79a` (all working batch verification) both pulled the Greenhouse demo board within minutes of each other.
- **Design Impact for Stage 3:**
  - Standard append-only writes in traditional data lakes cause duplicate counting in Gold metrics.
  - Apache Iceberg's ACID upsert / MERGE INTO ensures that the composite key `(source, source_job_id)` updates existing records and prevents duplicate rows in `silver_job_postings`.
  - Content hashing (`SHA-256` of normalized fields) distinguishes true updates from unchanged re-scrapes.

---

## 5. Date & Timestamp Analysis

- Non-null dates across all 8 sources use compliant ISO 8601 formatting (e.g., `2026-11-01T11:44:18.482375+00:00`).
- Date parsing handles millisecond and microsecond variations without timezone ambiguity.
- In Stage 3, Iceberg timestamps will use `TimestampType(with_timezone=True)` (Spark `TimestampType` in UTC) and partition transforms on `days(posted_at)` or `months(posted_at)`.

---

## 6. Skill Taxonomy & Distribution

Extracted skill occurrences across 456 postings:
- **Top Programming Languages & Frameworks:** Go (161), Python (65), TypeScript (52), Snowflake (50), CI/CD (43), SQL (41), Redis (30), Java (28), AWS (26), JavaScript (23), Kubernetes (20), C++ (18), Docker (16).
- **Iceberg Schema Design:** In addition to storing `required_skills` as an `array<string>` in `silver_job_postings`, a normalized child table `silver_job_skills` will be created:
  - Columns: `canonical_job_id`, `skill_name`, `skill_category`, `extracted_at`.
  - Enables sub-second analytical queries in Athena without expensive `CROSS JOIN UNNEST(required_skills)` operations.

---

## 7. Audit Conclusions & Architecture Mandates for Stage 3

1. **Deduplication Mandate:** Implement canonical IDs (`{source}:{source_job_id}`) and enforce MERGE INTO semantics in Iceberg Silver tables.
2. **FinOps & Athena Guardrails:** Partition `silver_job_postings` by `source` and `months(posted_at)` to enable efficient partition pruning and avoid full table scans.
3. **Salary Filter Mandate:** All Gold salary analytics must explicitly filter `WHERE salary_min IS NOT NULL OR salary_max IS NOT NULL`.
4. **Environment Isolation:** Maintain compatibility with local Spark 3.5 runtime, Python 3.11, Amazon Corretto JDK 17, and prepare matching AWS Glue 5.0 (Spark 3.5 / Python 3.11) job definitions.

