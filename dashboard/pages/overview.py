"""
dashboard/pages/overview.py

Executive Overview Page: High-level KPIs, summary trends, key breakdowns,
and automated executive insights.
"""
import sys
from pathlib import Path

# Ensure repository root is in sys.path
_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

import streamlit as st

from dashboard.components.charts import (
    render_hiring_trend_chart,
    render_remote_donut_chart,
    render_skill_demand_chart,
    render_top_companies_chart,
)
from dashboard.components.kpi_cards import render_kpi_card
from dashboard.data.loader import DataBundle
from dashboard.data.metrics import (
    compute_operational_sources_count,
    compute_quality_score_summary,
    compute_remote_percentage,
    compute_total_postings,
    compute_unique_companies,
    compute_unique_skills,
)


def render_page(bundle: DataBundle) -> None:
    """Render Executive Overview dashboard view."""
    st.markdown(
        """
        <div class="section-banner">
            <h2>📊 Executive Overview</h2>
            <p>Lakehouse-wide macro KPIs, hiring velocity, workforce remote trends, and market demand.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # 1. Top KPI Row (5 Metrics)
    total_postings = compute_total_postings(bundle.datasets)
    unique_companies = compute_unique_companies(bundle.datasets)
    unique_skills = compute_unique_skills(bundle.datasets)
    remote_pct = compute_remote_percentage(bundle.datasets)
    quality_summary = compute_quality_score_summary(bundle.datasets)

    col1, col2, col3, col4, col5 = st.columns(5)
    with col1:
        render_kpi_card("Total Postings", f"{total_postings:,}", "Ingested & Deduplicated", badge="Lakehouse Scale")
    with col2:
        render_kpi_card("Hiring Companies", f"{unique_companies:,}", "Active Organizations", badge="Unique Employers")
    with col3:
        render_kpi_card("Skills Monitored", f"{unique_skills:,}", "Taxonomy Footprint", badge="Tech Taxonomy")
    with col4:
        render_kpi_card("Remote Work %", f"{remote_pct:.1f}%", "Workplace Flexibility", badge="Remote Share")
    with col5:
        health_badge = "fresh" if quality_summary["is_healthy"] else "stale"
        score_val = f"{quality_summary.get('latest_score', 100.0):.1f}%"
        render_kpi_card("Pipeline Quality", score_val, "DQ Contract Score", badge="HEALTHY", badge_type=health_badge)

    st.markdown("---")

    # 2. Executive Insights Callout
    top_skill = "Python"
    if "gold_skill_demand" in bundle.datasets and not bundle.datasets["gold_skill_demand"].empty:
        top_skill = bundle.datasets["gold_skill_demand"].sort_values(by="demand_count", ascending=False).iloc[0]["skill_name"]

    top_source = "Arbeitnow"
    if "gold_source_posting_distribution" in bundle.datasets and not bundle.datasets["gold_source_posting_distribution"].empty:
        top_source = bundle.datasets["gold_source_posting_distribution"].sort_values(by="total_postings", ascending=False).iloc[0]["source"]

    st.info(
        f"💡 **Executive Insights:** Active hiring velocity reflects **{total_postings:,}** curated opportunities across "
        f"**{unique_companies:,}** companies. Top in-demand capability is **{top_skill}**, remote flexibility stands at **{remote_pct:.1f}%**, "
        f"and the primary ingested source provider is **{top_source}**."
    )

    # 3. Macro Visualizations (Row 1: Velocity Trend + Remote Distribution)
    row1_col1, row1_col2 = st.columns([3, 2])
    with row1_col1:
        trends_df = bundle.get("gold_daily_hiring_trends")
        st.plotly_chart(render_hiring_trend_chart(trends_df), use_container_width=True)
    with row1_col2:
        remote_df = bundle.get("gold_remote_vs_onsite")
        st.plotly_chart(render_remote_donut_chart(remote_df), use_container_width=True)

    # 4. Macro Visualizations (Row 2: Top Companies + Top Skills)
    row2_col1, row2_col2 = st.columns(2)
    with row2_col1:
        comp_df = bundle.get("gold_company_hiring_volume")
        st.plotly_chart(render_top_companies_chart(comp_df, top_n=8), use_container_width=True)
    with row2_col2:
        skill_df = bundle.get("gold_skill_demand")
        st.plotly_chart(render_skill_demand_chart(skill_df, top_n=8), use_container_width=True)


if __name__ == "__main__":
    st.set_page_config(page_title="Executive Overview - JobMarket Intelligence", page_icon="📊", layout="wide")
    from dashboard.app import get_cached_data_bundle, inject_custom_styles
    from dashboard.components.navigation import render_sidebar_navigation
    from dashboard.components.status import render_lakehouse_status_bar

    inject_custom_styles()
    selected_page_key, selected_mode = render_sidebar_navigation()
    bundle = get_cached_data_bundle(selected_mode)
    render_lakehouse_status_bar(bundle)
    render_page(bundle)

