"""
dashboard/pages/geography.py

Geographic & Remote Distribution Page: Regional job concentration,
workplace models (remote/hybrid/onsite), and regional filtering.
"""
import sys
from pathlib import Path

# Ensure repository root is in sys.path
_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

import streamlit as st

from dashboard.components.charts import (
    render_location_chart,
    render_remote_donut_chart,
)
from dashboard.components.kpi_cards import render_kpi_card
from dashboard.components.tables import render_styled_table
from dashboard.data.filters import filter_location_distribution
from dashboard.data.loader import DataBundle
from dashboard.data.metrics import compute_remote_percentage


def render_page(bundle: DataBundle) -> None:
    """Render Geographic & Remote Distribution view."""
    st.markdown(
        """
        <div class="section-banner">
            <h2>🌍 Geographic & Remote Distribution</h2>
            <p>Analyze regional talent demand, remote workplace flexibility, and city-level job clusters.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    loc_df = bundle.get("gold_location_distribution")
    remote_df = bundle.get("gold_remote_vs_onsite")

    if loc_df.empty or "location" not in loc_df.columns:
        st.warning("Location distribution dataset is currently empty or unavailable.")
        return

    # Filter Controls
    fc1, fc2 = st.columns([3, 2])
    with fc1:
        search_loc = st.text_input("Search Location / City / Country", placeholder="e.g. Berlin, London, Remote...")
    with fc2:
        top_n = st.slider("Display Top N Locations", min_value=5, max_value=40, value=15, step=5)

    filtered_loc = filter_location_distribution(loc_df, search_term=search_loc, top_n=top_n)

    # Metrics
    total_locations = loc_df["location"].nunique()
    top_loc_row = loc_df.sort_values(by="job_count", ascending=False).iloc[0]
    top_loc_name = str(top_loc_row["location"])
    top_loc_jobs = int(top_loc_row["job_count"])
    remote_pct = compute_remote_percentage(bundle.datasets)

    m1, m2, m3, m4 = st.columns(4)
    with m1:
        render_kpi_card("Locations Tracked", f"{total_locations:,}", "Unique Regional Clusters")
    with m2:
        render_kpi_card("Top Location", top_loc_name, f"{top_loc_jobs} Postings")
    with m3:
        render_kpi_card("Remote Adoption", f"{remote_pct:.1f}%", "Workplace Flexibility")
    with m4:
        onsite_pct = max(0.0, round(100.0 - remote_pct, 1))
        render_kpi_card("Onsite / Hybrid", f"{onsite_pct:.1f}%", "Location Bound Roles")

    # Visualizations
    v1, v2 = st.columns([3, 2])
    with v1:
        st.plotly_chart(render_location_chart(filtered_loc, top_n=top_n), use_container_width=True)
    with v2:
        st.plotly_chart(render_remote_donut_chart(remote_df), use_container_width=True)

    # Detailed Table
    render_styled_table(
        filtered_loc,
        title=f"Top {len(filtered_loc)} Regional Hubs",
        dataset_name="gold_location_distribution",
        generation_id=bundle.generation_id,
    )


if __name__ == "__main__":
    st.set_page_config(page_title="Geographic Distribution - JobMarket Intelligence", page_icon="🌍", layout="wide")
    from dashboard.app import get_cached_data_bundle, inject_custom_styles
    from dashboard.components.navigation import render_sidebar_navigation
    from dashboard.components.status import render_lakehouse_status_bar

    inject_custom_styles()
    selected_page_key, selected_mode = render_sidebar_navigation()
    bundle = get_cached_data_bundle(selected_mode)
    render_lakehouse_status_bar(bundle)
    render_page(bundle)

