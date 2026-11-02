"""
monitoring/config.py

Configuration parameters, thresholds, and operational baselines for the
JobMarket Lakehouse Monitoring and Alerting system.
"""
import os
from pathlib import Path
from typing import List

from monitoring.severity import MonitoringMode

# Project Paths
PROJECT_ROOT = Path(__file__).resolve().parent.parent
LOCAL_CACHE_DIR = PROJECT_ROOT / ".cache" / "jobmarket"
LOCAL_GOLD_DIR = PROJECT_ROOT / "data" / "gold"
LOCAL_CHECKPOINTS_DIR = PROJECT_ROOT / "data" / "checkpoints"
LOCAL_REPORTS_DIR = PROJECT_ROOT / "data" / "reports"
LOCAL_ICEBERG_DIR = PROJECT_ROOT / "data" / "silver" / "iceberg"
MONITORING_DIR = PROJECT_ROOT / "data" / "monitoring"
MONITORING_DB_PATH = MONITORING_DIR / "monitoring_state.db"
MONITORING_REPORTS_DIR = PROJECT_ROOT / "reports" / "monitoring"

# AWS Configuration (Read-Only)
AWS_PROFILE = os.getenv("AWS_PROFILE", "jobmarket")
AWS_REGION = os.getenv("AWS_DEFAULT_REGION", "us-east-1")
S3_BUCKET = os.getenv("JOBMARKET_LAKEHOUSE_BUCKET", "jobmarket-lakehouse-dev-3ef1081d")
GLUE_DATABASE = os.getenv("JOBMARKET_GLUE_DATABASE", "jobmarket_lakehouse")
ATHENA_WORKGROUP = os.getenv("JOBMARKET_ATHENA_WORKGROUP", "jobmarket_analytics")

# Operational Sources (8 Verified Ingestion Providers)
OPERATIONAL_SOURCES: List[str] = [
    "arbeitnow",
    "ashby",
    "greenhouse",
    "himalayas",
    "remotive",
    "lever",
    "smartrecruiters",
    "breezy",
]

# Expected 10 Gold Marts
EXPECTED_GOLD_MARTS: List[str] = [
    "gold_daily_hiring_trends",
    "gold_company_hiring_volume",
    "gold_source_posting_distribution",
    "gold_remote_vs_onsite",
    "gold_skill_demand",
    "gold_location_distribution",
    "gold_seniority_distribution",
    "gold_salary_benchmarks",
    "gold_source_reliability",
    "gold_data_quality_trends",
]

# Expected 4 Silver Iceberg Tables
EXPECTED_ICEBERG_TABLES: List[str] = [
    "silver_job_postings",
    "silver_job_skills",
    "silver_ingestion_runs",
    "silver_data_quality",
]

# Freshness Thresholds (in Hours)
GOLD_GENERATION_WARNING_HOURS = 48.0
GOLD_GENERATION_CRITICAL_HOURS = 96.0

LOCAL_CACHE_WARNING_HOURS = 24.0
LOCAL_CACHE_CRITICAL_HOURS = 72.0

INGESTION_RUN_WARNING_HOURS = 48.0
INGESTION_RUN_CRITICAL_HOURS = 96.0

CHECKPOINT_WARNING_HOURS = 48.0
CHECKPOINT_CRITICAL_HOURS = 96.0

DATA_QUALITY_PASS_THRESHOLD = 75.0
MAX_REJECTION_RATE_THRESHOLD = 0.25  # 25%

# Application Endpoints & Latencies
FASTAPI_DEFAULT_URL = os.getenv("JOBMARKET_API_URL", "http://127.0.0.1:8000")
FASTAPI_LATENCY_WARNING_MS = 250.0
FASTAPI_LATENCY_CRITICAL_MS = 1000.0

STREAMLIT_DEFAULT_URL = os.getenv("JOBMARKET_DASHBOARD_URL", "http://127.0.0.1:8501")

# FinOps & S3 Baselines
BASELINE_S3_OBJECT_COUNT = 289
BASELINE_S3_STORAGE_BYTES = 15222301  # ~15.22 MB
S3_GROWTH_PERCENT_THRESHOLD = 25.0  # 25% growth alert trigger
S3_GROWTH_ABSOLUTE_BYTES_THRESHOLD = 5 * 1024 * 1024  # 5 MB floor to prevent noise on small sizes

# Cost Estimation Unit Rates (us-east-1 standard rates)
COST_PER_GB_MONTH_S3_STORAGE = 0.023
COST_PER_1K_PUT_REQUESTS = 0.005
COST_PER_1K_GET_REQUESTS = 0.0004

