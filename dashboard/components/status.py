"""
dashboard/components/status.py

Header status bar component displaying Lakehouse pipeline generation,
freshness badge, data source mode, and data quality health.
"""
from datetime import datetime
from pathlib import Path
import sys
from typing import Optional

# Ensure repository root is in sys.path
_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

# pyrefly: ignore[missing-import]
import streamlit as st

from dashboard.data.loader import DataBundle
from dashboard.data.metrics import compute_freshness_status


def render_lakehouse_status_bar(bundle: DataBundle) -> None:
    """Render a cohesive status bar at the top of the dashboard."""
    status_code, age_hours, age_desc = compute_freshness_status(bundle.generation_timestamp)
    badge_cls = {
        "FRESH": "status-badge-fresh",
        "AGING": "status-badge-aging",
        "STALE": "status-badge-stale",
    }.get(status_code, "status-badge-info")

    gen_display = bundle.generation_id
    if len(gen_display) > 28:
        gen_display = gen_display[:25] + "..."

    mode_display = bundle.cache_mode.upper()
    valid_count = len(bundle.datasets)
    total_expected = 10
    datasets_badge = f"{valid_count}/{total_expected} Marts Validated"

    status_html = f"""
    <div class="lakehouse-status-bar">
        <div>
            <strong style="color: #FFFFFF;">Lakehouse Generation:</strong> 
            <span style="font-family: monospace; color: #00E5FF;">{gen_display}</span>
        </div>
        <div>
            <span class="{badge_cls}">● {age_desc}</span>
        </div>
        <div>
            <span class="status-badge-info">MODE: {mode_display}</span>
        </div>
        <div>
            <span style="color: #94A3B8;">{datasets_badge}</span>
        </div>
    </div>
    """
    st.markdown(status_html, unsafe_allow_html=True)


def render_data_source_banner(bundle: DataBundle) -> None:
    """Tell the viewer plainly whether they are looking at real or synthetic data."""
    if bundle.cache_mode == "demo":
        st.warning(
            "Showing **synthetic demo data** (deterministic fixtures), not real job postings. "
            "Run the ingestion pipeline to populate live data.",
            icon="🧪",
        )
        return

    postings = None
    volume = bundle.datasets.get("gold_company_hiring_volume")
    if volume is not None and not volume.empty and "total_postings" in volume.columns:
        postings = int(volume["total_postings"].sum())
    generated = (
        bundle.generation_timestamp.strftime("%Y-%m-%d %H:%M UTC")
        if bundle.generation_timestamp
        else "unknown time"
    )
    count_text = f"{postings:,} postings across " if postings is not None else ""
    st.success(
        f"Showing **live data** from public job-board APIs: {count_text}"
        f"{len(bundle.datasets)} gold marts, generated {generated}.",
        icon="✅",
    )

