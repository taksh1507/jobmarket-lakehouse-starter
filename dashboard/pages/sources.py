"""
dashboard/pages/sources.py

Source Reliability Page: Ingestion source distribution, API connector health,
error rates, and upstream pipeline telemetry.
"""
import sys
from pathlib import Path

# Ensure repository root is in sys.path
_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

import streamlit as st

from dashboard.components.charts import (
    render_source_distribution_chart,
    render_source_reliability_chart,
)
from dashboard.components.kpi_cards import render_kpi_card
from dashboard.components.tables import render_styled_table
from dashboard.data.loader import DataBundle


def render_page(bundle: DataBundle) -> None:
    """Render Source Reliability view."""
    st.markdown(
        """
        <div class="section-banner">
            <h2>🔌 Source Reliability & Ingestion Health</h2>
            <p>Monitor API connector uptime, ingestion volume distribution, and error rate telemetry.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    src_dist = bundle.get("gold_source_posting_distribution")
    src_rel = bundle.get("gold_source_reliability")

    if src_dist.empty or "source" not in src_dist.columns:
        st.warning("Source distribution dataset is currently empty or unavailable.")
        return

    # Ingestion Telemetry Metrics
    active_sources_count = src_dist["source"].nunique()
    total_records = src_dist["total_postings"].sum() if "total_postings" in src_dist.columns else 0

    total_success = 0
    total_failed = 0
    if not src_rel.empty and "successful_syncs" in src_rel.columns:
        total_success = int(src_rel["successful_syncs"].sum())
        total_failed = int(src_rel["failed_syncs"].sum()) if "failed_syncs" in src_rel.columns else 0

    total_syncs = total_success + total_failed
    sync_success_rate = round(float(total_success / max(1, total_syncs)) * 100, 1)

    m1, m2, m3, m4 = st.columns(4)
    with m1:
        render_kpi_card("Active Connectors", f"{active_sources_count}", "Operational API Feeds")
    with m2:
        render_kpi_card("Ingested Postings", f"{total_records:,}", "Aggregated Bronze -> Gold")
    with m3:
        render_kpi_card("Sync Success Rate", f"{sync_success_rate:.1f}%", f"{total_success}/{total_syncs} Runs Successful")
    with m4:
        avg_err = 0.0
        if not src_rel.empty and "error_rate" in src_rel.columns:
            avg_err = round(float(src_rel["error_rate"].mean()) * 100, 2)
        badge_type = "fresh" if avg_err < 5.0 else "stale"
        render_kpi_card("Avg Error Rate", f"{avg_err:.2f}%", "Connector Fault Rate", badge="UPSTREAM HEALTH", badge_type=badge_type)

    # Visualizations
    v1, v2 = st.columns(2)
    with v1:
        st.plotly_chart(render_source_distribution_chart(src_dist), use_container_width=True)
    with v2:
        st.plotly_chart(render_source_reliability_chart(src_rel), use_container_width=True)

    # Detailed Table
    render_styled_table(
        src_dist,
        title="Source Posting Distribution",
        dataset_name="gold_source_posting_distribution",
        generation_id=bundle.generation_id,
    )

    if not src_rel.empty:
        render_styled_table(
            src_rel,
            title="Connector Reliability & Sync History",
            dataset_name="gold_source_reliability",
            generation_id=bundle.generation_id,
        )


if __name__ == "__main__":
    st.set_page_config(page_title="Source Reliability - JobMarket Intelligence", page_icon="🔌", layout="wide")
    from dashboard.app import get_cached_data_bundle, inject_custom_styles
    from dashboard.components.navigation import render_sidebar_navigation
    from dashboard.components.status import render_lakehouse_status_bar

    inject_custom_styles()
    selected_page_key, selected_mode = render_sidebar_navigation()
    bundle = get_cached_data_bundle(selected_mode)
    render_lakehouse_status_bar(bundle)
    render_page(bundle)

