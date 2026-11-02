"""
dashboard/pages/companies.py

Company Hiring Insights Page: Organization hiring volume, remote adoption,
and market concentration analysis.
"""
import sys
from pathlib import Path

# Ensure repository root is in sys.path
_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

import streamlit as st

from dashboard.components.charts import render_top_companies_chart
from dashboard.components.kpi_cards import render_kpi_card
from dashboard.components.tables import render_styled_table
from dashboard.data.filters import filter_company_volume
from dashboard.data.loader import DataBundle


def render_page(bundle: DataBundle) -> None:
    """Render Company Hiring Insights view."""
    st.markdown(
        """
        <div class="section-banner">
            <h2>🏢 Company Hiring Insights</h2>
            <p>Track top hiring organizations, employer remote adoption, and talent acquisition concentration.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    raw_df = bundle.get("gold_company_hiring_volume")
    if raw_df.empty or "company_name" not in raw_df.columns:
        st.warning("Company hiring volume dataset is currently empty or unavailable.")
        return

    # Filter Controls
    fc1, fc2, fc3 = st.columns([3, 2, 2])
    with fc1:
        search_kw = st.text_input("Search Company Name", placeholder="e.g. Google, Amazon, Canonical...")
    with fc2:
        min_postings = st.number_input("Minimum Postings", min_value=1, max_value=100, value=1, step=1)
    with fc3:
        top_n = st.slider("Display Top N Companies", min_value=5, max_value=50, value=15, step=5)

    filtered_df = filter_company_volume(
        raw_df,
        search_term=search_kw,
        top_n=top_n,
        min_postings=min_postings,
    )

    # Market Concentration Metrics
    total_companies = raw_df["company_name"].nunique()
    total_jobs = raw_df["total_postings"].sum() if "total_postings" in raw_df.columns else 0
    top_10_jobs = raw_df.sort_values(by="total_postings", ascending=False).head(10)["total_postings"].sum()
    concentration_pct = round(float(top_10_jobs / max(1, total_jobs)) * 100, 1)

    top_employer_row = raw_df.sort_values(by="total_postings", ascending=False).iloc[0]
    top_employer = top_employer_row["company_name"]
    top_employer_vol = int(top_employer_row["total_postings"])

    m1, m2, m3, m4 = st.columns(4)
    with m1:
        render_kpi_card("Hiring Companies", f"{total_companies:,}", "Active Organizations")
    with m2:
        render_kpi_card("Top Employer", top_employer, f"{top_employer_vol} Open Roles")
    with m3:
        render_kpi_card("Top 10 Share", f"{concentration_pct:.1f}%", "Market Concentration")
    with m4:
        remote_orgs = 0
        if "remote_postings_count" in raw_df.columns:
            remote_orgs = int((raw_df["remote_postings_count"] > 0).sum())
        render_kpi_card("Remote Employers", f"{remote_orgs}", "Hiring Remote Roles")

    # Chart
    st.plotly_chart(render_top_companies_chart(filtered_df, top_n=top_n), use_container_width=True)

    # Detailed Table
    render_styled_table(
        filtered_df,
        title=f"Top {len(filtered_df)} Hiring Organizations",
        dataset_name="gold_company_hiring_volume",
        generation_id=bundle.generation_id,
    )


if __name__ == "__main__":
    st.set_page_config(page_title="Company Hiring - JobMarket Intelligence", page_icon="🏢", layout="wide")
    from dashboard.app import get_cached_data_bundle, inject_custom_styles
    from dashboard.components.navigation import render_sidebar_navigation
    from dashboard.components.status import render_lakehouse_status_bar

    inject_custom_styles()
    selected_page_key, selected_mode = render_sidebar_navigation()
    bundle = get_cached_data_bundle(selected_mode)
    render_lakehouse_status_bar(bundle)
    render_page(bundle)

