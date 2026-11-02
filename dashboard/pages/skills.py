"""
dashboard/pages/skills.py

Skills Intelligence Page: Skill demand taxonomy, category filtering,
and market penetration analysis.
"""
import sys
from pathlib import Path

# Ensure repository root is in sys.path
_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

import streamlit as st

from dashboard.components.charts import render_skill_demand_chart
from dashboard.components.kpi_cards import render_kpi_card
from dashboard.components.tables import render_styled_table
from dashboard.data.filters import filter_skill_demand
from dashboard.data.loader import DataBundle


def render_page(bundle: DataBundle) -> None:
    """Render Skills Intelligence view."""
    st.markdown(
        """
        <div class="section-banner">
            <h2>⚡ Skills Intelligence & Demand</h2>
            <p>Explore high-growth tech competencies, category specializations, and market penetration.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    raw_df = bundle.get("gold_skill_demand")
    if raw_df.empty or "skill_name" not in raw_df.columns:
        st.warning("Skill demand dataset is currently empty or unavailable.")
        return

    # Extract available categories
    categories = ["All"]
    if "skill_category" in raw_df.columns:
        raw_cats = sorted(raw_df["skill_category"].dropna().unique().tolist())
        categories.extend(raw_cats)

    # Filter Controls
    fc1, fc2, fc3 = st.columns([2, 2, 2])
    with fc1:
        selected_category = st.selectbox("Filter by Category", options=categories, index=0)
    with fc2:
        search_kw = st.text_input("Search Skill Name", placeholder="e.g. Python, AWS, Docker...")
    with fc3:
        top_n = st.slider("Display Top N Skills", min_value=5, max_value=50, value=15, step=5)

    filtered_df = filter_skill_demand(
        raw_df,
        category=selected_category if selected_category != "All" else None,
        search_term=search_kw,
        top_n=top_n,
    )

    # Metrics Row
    unique_skills_count = raw_df["skill_name"].nunique()
    total_skill_mentions = int(raw_df["demand_count"].sum()) if "demand_count" in raw_df.columns else 0
    top_skill_name = raw_df.sort_values(by="demand_count", ascending=False).iloc[0]["skill_name"]
    top_skill_count = int(raw_df.sort_values(by="demand_count", ascending=False).iloc[0]["demand_count"])

    m1, m2, m3, m4 = st.columns(4)
    with m1:
        render_kpi_card("Skills Monitored", f"{unique_skills_count}", "Active Taxonomy Footprint")
    with m2:
        render_kpi_card("Total Mentions", f"{total_skill_mentions:,}", "Aggregate Frequency")
    with m3:
        render_kpi_card("Top In-Demand", top_skill_name, f"{top_skill_count} Postings")
    with m4:
        render_kpi_card("Active Categories", f"{len(categories)-1}", "Domain Classifications")

    # Chart
    st.plotly_chart(render_skill_demand_chart(filtered_df, top_n=top_n), use_container_width=True)

    # Detailed Table
    render_styled_table(
        filtered_df,
        title=f"Top {len(filtered_df)} Skill Demand Records",
        dataset_name="gold_skill_demand",
        generation_id=bundle.generation_id,
    )


if __name__ == "__main__":
    st.set_page_config(page_title="Skills Intelligence - JobMarket Intelligence", page_icon="⚡", layout="wide")
    from dashboard.app import get_cached_data_bundle, inject_custom_styles
    from dashboard.components.navigation import render_sidebar_navigation
    from dashboard.components.status import render_lakehouse_status_bar

    inject_custom_styles()
    selected_page_key, selected_mode = render_sidebar_navigation()
    bundle = get_cached_data_bundle(selected_mode)
    render_lakehouse_status_bar(bundle)
    render_page(bundle)

