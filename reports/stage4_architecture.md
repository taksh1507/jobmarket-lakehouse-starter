# JobMarket Lakehouse — Stage 4.1: Automated Pipeline Orchestration Architecture

**Project:** JobMarket Lakehouse  
**Author:** Senior AWS Data Engineer, Data Platform Architect & DevOps Engineer  
**Date:** November 2, 2026  
**Environment:** AWS `us-east-1` | **Profile:** `jobmarket` | **S3:** `jobmarket-lakehouse-dev-3ef1081d`  

---

## 1. Executive Summary

Stage 4 transitions the JobMarket Lakehouse from manual stage executions to an automated, resilient, and cost-optimized orchestration architecture. 

The existing platform baseline consists of:
- **8 Working API Sources:** Arbeitnow, Ashby, Breezy, Greenhouse, Himalayas, Lever, Remotive, SmartRecruiters.
- **437 Unique Postings & 1,302 Skills:** Normalized compensation with full-time annualization (2,080 hrs/yr, 12 mos/yr) and currency segregation.
- **4 Silver Apache Iceberg Tables:** `silver_job_postings`, `silver_job_skills`, `silver_ingestion_runs`, `silver_data_quality`.
- **10 Gold Analytical Marts:** Pre-aggregated Parquet data marts for downstream reporting.
- **89 Automated Tests Passing:** 100% pass rate across Python 3.11 and 3.14.

This document evaluates four orchestration approaches against cost, execution limits, JVM/PySpark compatibility, and operational reliability, providing the technical justification for the selected architecture.

---

## 2. Orchestration Architecture Evaluation

| Criterion | Option 1: Apache Airflow (MWAA) | Option 2: EventBridge + AWS Lambda | Option 3: AWS Step Functions + ECS Fargate | Option 4: GitHub Actions + Serverless Python Orchestrator (Selected) |
| :--- | :--- | :--- | :--- | :--- |
| **Idle Monthly Cost** | **$350.00 – $365.00** (Minimum `mw1.small` 24/7 environment) | **$0.00** | **$0.00** (Zero idle resources) | **$0.00** (2,000 free runner mins/month) |
| **Execution Cost per Run** | Included in base fee | ~$0.0001 (requests + GB-s) | ~$0.004 (Fargate 2 vCPU 0.25h) | **$0.00** |
| **Execution Limit** | None (Hours/Days) | **15 minutes hard ceiling** | 14 days (Standard Workflow) | **6 hours per workflow** |
| **Compute Environment** | Airflow Celery / ECS workers | Ephemeral Firecracker MicroVM | Containerized task (Docker) | Standard Linux/macOS/Windows Runner |
| **PySpark / JVM Support** | Supported via heavy workers | **Extremely Poor:** Cold starts, 250MB / 10GB container limit, JVM memory overhead | Excellent (custom Docker image) | **Native:** Supports OpenJDK 17 + Python 3.11/3.14 out of the box |
| **Failure Recovery** | DAG task retries | Dead Letter Queues (DLQ) | Native state machine retries | **Checkpoints + Stage Resumption** |
| **State Visualization** | Airflow Web UI | Step Functions Console | Step Functions Console | GitHub Actions UI + JSON Telemetry |
| **FinOps Compliance** | **VIOLATION:** Huge recurring idle fee | Compliant | Compliant | **MAXIMUM:** $0 idle, $0 compute on free runner |

---

## 3. Evaluation Analysis by Candidate

### Option 1: Apache Airflow (Amazon MWAA / EC2 Self-Hosted)
- **Strengths:** Industry standard for complex data workflows, rich DAG visualizer, extensive operator ecosystem.
- **Fatal Weakness:** MWAA has a minimum charge of **$0.49/hour (~$355/month)** just to keep the scheduler and web server alive, even with zero jobs running. Self-hosting on an EC2 `t3.medium` requires ~$30/month for compute + EBS + NAT Gateway (~$32/mo) = **~$65–$70/month**.
- **Verdict: REJECTED.** Violates the project's zero-idle-cost requirement.

### Option 2: EventBridge Scheduler + AWS Lambda
- **Strengths:** True serverless, near-zero cost for low-frequency execution.
- **Fatal Weakness:** AWS Lambda enforces a strict **15-minute execution limit**. While suitable for lightweight HTTP fetching, packaging PySpark, PyIceberg, and Java OpenJDK 17 into a Lambda container requires a ~3 GB Docker image, suffers from high cold start latency, and risks memory exhaustion on batch Iceberg compaction.
- **Verdict: REJECTED FOR SPARK.** Suitable as an API ingestion trigger, but inadequate for end-to-end lakehouse transformations.

### Option 3: AWS Step Functions + On-Demand ECS Fargate / AWS Glue
- **Strengths:** Serverless, visually auditable state machine, native retry and catch blocks, zero idle cost.
- **Considerations:** Requires deploying ECS task definitions, ECR repositories, VPC subnets, and CloudWatch log groups. Excellent cloud-native option for Stage 4.2+ evolution.
- **Verdict: SECONDARY / CLOUD EVOLUTION TARGET.**

### Option 4: GitHub Actions Scheduled Workflows + Modular Python Orchestrator (SELECTED)
- **Strengths:**
  1. **Zero AWS Idle Cost:** Runs entirely on GitHub-hosted infrastructure without spinning up paid AWS instances.
  2. **6-Hour Execution Ceiling:** Ample headroom for multi-source ingestion, schema normalization, Iceberg ACID upserts, and Gold aggregations.
  3. **Native PySpark & Java Support:** GitHub runners natively support OpenJDK 17 and Python 3.11 with 16 GB RAM and 4 vCPUs.
  4. **State Machine & Checkpointing:** The core engine is decoupled into a modular Python package (`jobmarket.orchestration`), allowing identical execution locally, in GitHub Actions, or on AWS ECS/Fargate.
  5. **Auditable CI/CD:** Complete integration of unit testing, SQL validation, Terraform format checks, and secret scanning.
- **Verdict: SELECTED ARCHITECTURE.**

---

## 4. End-to-End Orchestration Architecture Diagram

```mermaid
flowchart TD
    subgraph Trigger["1. Trigger & Scheduling"]
        T1["Cron Schedule (06:00 UTC)"] --> ORCH
        T2["Manual Workflow Dispatch"] --> ORCH
        T3["Local CLI (jobmarket orchestrate run)"] --> ORCH
    end

    subgraph CoreEngine["2. Resilient Pipeline Orchestrator (jobmarket.orchestration)"]
        ORCH["PipelineOrchestrator"] --> CP["Checkpoint Manager"]
        
        subgraph Stage1["Stage 1: Source API Ingestion"]
            S1["Async Multi-Source Ingestion<br/>(Arbeitnow, Ashby, Greenhouse, etc.)"]
            S1 --> S1_RETRY["Exponential Backoff & Jitter<br/>(Max 3 Retries)"]
            S1_RETRY --> S1_ISO["Source Failure Isolation<br/>(1 Failed Source ≠ Total Failure)"]
        end

        subgraph Stage2["Stage 2: Bronze S3 Storage"]
            S2["Partitioned S3 Upload<br/>(bronze/source=.../year=.../month=.../day=...)"]
            S2 --> S2_MANIFEST["Manifest & SHA-256 Checksums"]
        end

        subgraph Stage3["Stage 3: Input Validation Gate"]
            S3["Schema & Payload Conformance<br/>(Check non-empty, valid JSON)"]
        end

        subgraph Stage4["Stage 4: Silver Lakehouse Transformations"]
            S4["PySpark & PyIceberg Processing"]
            S4 --> S4_SALARY["Salary Normalization<br/>(2,080h / 12m Multipliers)"]
            S4 --> S4_STATUS["Observation Semantics<br/>(RECENTLY_OBSERVED)"]
            S4 --> S4_DEDUP["ACID Upsert & Deduplication<br/>(Content Hash Matching)"]
            S4_DEDUP --> S4_COMMIT["Safe Iceberg Commit<br/>(Snapshot v3 Preserved)"]
        end

        subgraph Stage5["Stage 5: Data Quality Gatekeeper"]
            S5{"Quality Score >= 75%?"}
            S5 -- "NO (< 75%)" --> S5_HALT["HALT PIPELINE<br/>Block Gold Publication"]
            S5 -- "YES (>= 75%)" --> S6
        end

        subgraph Stage6["Stage 6: Gold Marts Compilation"]
            S6["Generate 10 Analytical Marts<br/>(Daily Trends, Skills, Salary, Modality)"]
            S6 --> S6_STORAGE["Parquet & JSON Storage<br/>(Isolated Prefixes in S3)"]
        end

        subgraph Stage7["Stage 7: AWS Glue & Athena Sync"]
            S7["Update Glue Catalog Metadata"]
            S7 --> S7_ATHENA["Athena Engine 3 Queries<br/>(1 GB FinOps Scan Guardrail)"]
        end

        subgraph Stage8["Stage 8: Telemetry & Checkpoints"]
            S8["Generate Run Telemetry<br/>(pipeline_run_<id>.json)"]
            S8 --> S8_CP["Save Checkpoint<br/>(Enable Partial Resumption)"]
        end
    end

    ORCH --> Stage1
    Stage1 --> Stage2
    Stage2 --> Stage3
    Stage3 --> Stage4
    Stage4 --> Stage5
    Stage6 --> Stage7
    Stage7 --> Stage8

    classDef stageBox fill:#f9f9f9,stroke:#333,stroke-width:1px;
    classDef gateBox fill:#fff3cd,stroke:#ffc107,stroke-width:2px;
    classDef haltBox fill:#f8d7da,stroke:#dc3545,stroke-width:2px;
    class S5 gateBox;
    class S5_HALT haltBox;
```

---

## 5. Architectural Invariants Enforced

1. **Deterministic Idempotency:** Running the orchestrator multiple times against identical Bronze source batches never creates duplicate rows. Silver records strictly maintain canonical ID integrity.
2. **Quality Gatekeeping:** If data quality violations drop the dataset quality score below the configured threshold (default: 75.0%), the pipeline halts immediately. Flawed records are never published to Gold analytical marts.
3. **Safe Iceberg Schema Evolution:** Silver tables evolve schemas non-destructively through additive column definitions, preserving historical snapshot lineage.
4. **Isolated Source Failures:** A network failure or rate limit on an individual API (e.g. Himalayas) is quarantined and logged without aborting ingestion for healthy sources (e.g. Greenhouse or Arbeitnow).
5. **Partial Resumption:** Every pipeline stage writes a persistent JSON checkpoint. If a transient error occurs during Gold generation, the pipeline can be resumed directly from the failed stage with `--resume <run_id>`.
6. **Zero Cloud Mutations in Dry-Run:** Invoking `jobmarket orchestrate run --dry-run` executes all planning, validation, and simulated transformations with a mathematical guarantee of zero S3 writes, zero Glue catalog edits, and zero AWS charges.

