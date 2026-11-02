"""
api/config.py

Configuration parameters and runtime settings for the JobMarket Lakehouse Analytics API.
"""
import os
from typing import List, Optional

# API Metadata
API_TITLE = "JobMarket Lakehouse Analytics API"
API_VERSION = "1.0.0"
API_PREFIX = "/api/v1"
API_DESCRIPTION = """
Production-grade, read-only REST API exposing validated Gold analytical lakehouse datasets.
Built for high-performance analytics, caching, and external dashboard integration without cloud costs.
"""

# Runtime Network Binding
API_HOST = os.getenv("JOBMARKET_API_HOST", "127.0.0.1")
API_PORT = int(os.getenv("JOBMARKET_API_PORT", "8000"))

# Data Mode: 'local' (default), 'demo', 's3_synced'
DATA_MODE = os.getenv("JOBMARKET_DATA_MODE", "local").lower()

# In-Memory Cache TTL (in seconds)
CACHE_TTL_SECONDS = int(os.getenv("JOBMARKET_API_CACHE_TTL_SECONDS", "300"))

# Optional API Key Authentication
API_KEY: Optional[str] = os.getenv("JOBMARKET_API_KEY", None)

# CORS Policy (Localhost Restrictive Defaults)
ALLOWED_ORIGINS: List[str] = [
    "http://127.0.0.1:8501",
    "http://localhost:8501",
    "http://127.0.0.1:8000",
    "http://localhost:8000",
]
