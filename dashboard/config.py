"""
dashboard/config.py

Configuration parameters, styling constants, and runtime settings
for the JobMarket Intelligence dashboard.
"""
import os
from pathlib import Path
from typing import Dict, List

# Runtime Data Mode: 'local', 's3_synced', 'demo'
DATA_MODE = os.getenv("JOBMARKET_DATA_MODE", "local").lower()

# Filesystem Paths
PROJECT_ROOT = Path(__file__).resolve().parent.parent
CACHE_DIR = PROJECT_ROOT / ".cache" / "jobmarket"
LOCAL_GOLD_DIR = PROJECT_ROOT / "data" / "gold"
CURRENT_JSON = CACHE_DIR / "current.json"
FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures"

# Application Metadata
APP_TITLE = "JobMarket Intelligence"
APP_SUBTITLE = "Cloud Lakehouse Analytics & Hiring Market Insights"
APP_ATTRIBUTION = "Powered by AWS S3, Apache Iceberg, Glue and Gold Analytics"
APP_VERSION = "1.0.0 (Stage 6 Production)"

# Freshness Thresholds (in hours)
FRESH_THRESHOLD_HOURS = 24.0
AGING_THRESHOLD_HOURS = 72.0

# Expected Gold Datasets
EXPECTED_GOLD_DATASETS = [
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

# Theme Colors (Dark Modern Lakehouse Palette)
THEME = {
    "bg_main": "#0E1117",
    "bg_card": "#181C24",
    "bg_card_secondary": "#202531",
    "border": "#2D3446",
    "text_primary": "#FFFFFF",
    "text_secondary": "#94A3B8",
    "text_muted": "#64748B",
    "accent_cyan": "#00E5FF",
    "accent_blue": "#3B82F6",
    "accent_indigo": "#6366F1",
    "status_fresh": "#10B981",    # Emerald Green
    "status_aging": "#F59E0B",    # Amber
    "status_stale": "#EF4444",    # Rose Red
    "chart_palette": [
        "#00E5FF", "#3B82F6", "#8B5CF6", "#EC4899",
        "#10B981", "#F59E0B", "#14B8A6", "#6366F1"
    ]
}

# Navigation Pages
PAGES = {
    "overview": {"title": "Executive Overview", "icon": "📊"},
    "hiring_trends": {"title": "Hiring Trends", "icon": "📈"},
    "skills": {"title": "Skills Intelligence", "icon": "⚡"},
    "companies": {"title": "Company Hiring", "icon": "🏢"},
    "salaries": {"title": "Salary Intelligence", "icon": "💰"},
    "geography": {"title": "Geographic & Remote", "icon": "🌍"},
    "sources": {"title": "Source Reliability", "icon": "🔌"},
    "data_quality": {"title": "Data Quality & Health", "icon": "🛡️"},
    "platform_health": {"title": "Platform Health & Ops", "icon": "🛰️"},
}

