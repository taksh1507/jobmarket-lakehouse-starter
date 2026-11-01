# JobMarket Lakehouse — Stage 3.1: Data Quality & Compensation Verification

**Environment:** AWS `us-east-1` | **Profile:** `jobmarket` | **User:** `jobmarket-dev` (`arn:aws:iam::163362******:user/jobmarket-dev`)  
**Date:** November 1, 2026 | **Author:** Senior AWS Data Engineer & Platform Architect  

---

## 1. Executive Summary

This verification report confirms that all data quality and compensation anomalies identified in Stage 3 have been resolved. The enhanced pipeline was executed locally against raw Bronze payloads from all 8 live API sources, producing a validated Silver Apache Iceberg dataset and 10 Gold analytical marts.

**Key Baseline Metrics:**
- **Total Ingested Raw Postings:** 456
- **Valid Unique Silver Postings:** **437**
- **Quarantined Records:** 0
- **Duplicate Records Prevented:** 19
- **Extracted Job Skills:** 1,302
- **Automated Tests Passing:** **84 / 84** (100%)
- **Athena SQL Queries Passing:** **16 / 16** (100%)

---

## 2. Ingestion & Observation Breakdown by API Source

The table below reflects the results of Athena Query 01 (`01_total_active_jobs_by_source.sql`), distinguishing observed collection volume from provider-confirmed active status:

| API Source | Total Observed Postings | Source-Confirmed Active | Unique Companies | Market Share | Earliest Observed | Latest Observed |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **arbeitnow** | 300 | 0 | 173 | 68.65% | 2026-10-30 12:01:15 | 2026-11-01 15:25:15 |
| **ashby** | 74 | 0 | 1 | 16.93% | 2024-03-04 19:59:08 | 2026-10-31 05:53:41 |
| **greenhouse** | 19 | 0 | 1 | 4.35% | 2026-11-01 18:44:30 | 2026-11-01 18:44:30 |
| **himalayas** | 19 | 0 | 16 | 4.35% | 2026-10-15 23:39:30 | 2026-11-01 17:11:52 |
| **remotive** | 12 | 0 | 9 | 2.75% | 2026-10-02 19:00:06 | 2026-10-29 23:52:41 |
| **lever** | 10 | 0 | 1 | 2.29% | 2017-01-18 01:59:55 | 2026-09-02 00:15:08 |
| **smartrecruiters**| 2 | 0 | 1 | 0.46% | 2026-10-27 16:31:40 | 2026-10-28 20:44:43 |
| **breezy** | 1 | 0 | 1 | 0.23% | 2026-11-01 18:44:30 | 2026-11-01 18:44:30 |
| **Total** | **437** | **0** | **203** | **100.0%** | — | — |

*Note on Confirmed Active:* Since public recruitment API feeds do not transmit real-time closed-job webhooks, all 437 postings are classified accurately as `RECENTLY_OBSERVED` rather than falsely labeled `ACTIVE`.

---

## 3. Salary Normalization: Before vs. After Comparison

The table below contrasts the flawed Stage 3 compensation figures with the verified Stage 3.1 metrics:

### Stage 3 Baseline (Flawed Multi-Currency & Unannualized Rates)
| Seniority Level | Currency | Sample Size | Avg Min | Avg Max | Median Salary | Flaw Description |
| :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| **EXECUTIVE** | Blended | 2 | $170,500 | $215,500 | $215,500 | Blended EUR & USD |
| **LEAD** | Blended | 6 | $85,667 | $128,500 | $145,000 | Blended currencies |
| **MID** | Blended | 5 | $35,084 | $40,462 | **$100.00** | **CRITICAL:** Hourly rates ($50–$100/hr) treated as annual! |
| **SENIOR** | Blended | 1 | $3,000 | $6,000 | **$6,000.00** | **CRITICAL:** Monthly rate ($6k/mo) treated as annual! |

### Stage 3.1 Hardened (Strict Annualization & Currency Segregation)
| Seniority Level | Currency | Sample Size | Avg Min Annualized | Avg Max Annualized | Median Annualized Salary | Resolution Status |
| :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| **EXECUTIVE** | **EUR** | 1 | $140,000.00 | $180,000.00 | **$180,000.00** | Strictly segregated EUR |
| **EXECUTIVE** | **USD** | 1 | $201,000.00 | $251,000.00 | **$251,000.00** | Verified annual USD |
| **LEAD** | **USD** | 6 | $85,667.00 | $128,500.00 | **$145,000.00** | Verified annual USD |
| **MID** | **USD** | 5 | $87,480.00 | $100,904.00 | **$87,000.00** | **RESOLVED:** Hourly rates multiplied by 2,080 hrs |
| **SENIOR** | **USD** | 1 | $36,000.00 | $72,000.00 | **$72,000.00** | **RESOLVED:** Monthly rates multiplied by 12 mos |
| **UNSPECIFIED** | **USD** | 4 | $378,000.00 | $525,000.00 | **$122,500.00** | Verified annual USD |

---

## 4. Deduplication & Idempotency Audit

Query 13 (`13_deduplication_audit.sql`) executes a duplicate detection scan:
```sql
SELECT canonical_job_id, COUNT(*) AS duplicate_count
FROM jobmarket_lakehouse.silver_job_postings
GROUP BY canonical_job_id
HAVING COUNT(*) > 1;
```
- **Query Result:** **0 rows returned**.
- **Conclusion:** Deduplication is 100% effective. Every canonical job posting exists exactly once in the Silver lakehouse.

---

## 5. Automated Test Suite Execution Evidence

All 84 unit tests passed across both Python environments:
- **Python 3.14 (Host):** `84 passed in 9.64s`
- **Python 3.11 (`.venv_spark`):** `84 passed in 17.39s`

```
tests/unit/test_adapters.py ...................                          [ 22%]
tests/unit/test_cli.py ........                                          [ 32%]
tests/unit/test_gold_analytics.py .....                                  [ 38%]
tests/unit/test_iceberg_pipeline.py ...                                  [ 41%]
tests/unit/test_ingestion_engine.py ....                                 [ 46%]
tests/unit/test_normalization.py ........                                [ 55%]
tests/unit/test_quality.py ....                                          [ 60%]
tests/unit/test_registry.py ....                                         [ 65%]
tests/unit/test_s3_storage.py .......                                    [ 73%]
tests/unit/test_salary_normalization.py ..........                       [ 85%]
tests/unit/test_schema.py .....                                          [ 91%]
tests/unit/test_spark_transform.py ......                                [ 98%]
tests/unit/test_storage.py .                                             [100%]
============================= 84 passed in 9.64s ==============================
```

