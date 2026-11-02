"""
dashboard/pages/salaries.py

Salary Intelligence Page: Strict currency separation, seniority compensation benchmarks,
and sample size transparency.
"""
import sys
from pathlib import Path

# Ensure repository root is in sys.path
_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

import streamlit as st

from dashboard.components.charts import (
    render_salary_benchmarks_chart,
    render_seniority_distribution_chart,
)
from dashboard.components.kpi_cards import render_kpi_card
from dashboard.components.tables import render_styled_table
from dashboard.data.filters import filter_salary_benchmarks
from dashboard.data.loader import DataBundle
from dashboard.data.metrics import compute_salary_benchmarks_summary


def render_page(bundle: DataBundle) -> None:
    """Render Salary Intelligence view with strict currency separation."""
    st.markdown(
        """
        <div class="section-banner">
            <h2>💰 Salary & Compensation Intelligence</h2>
            <p>Analyze role compensation bands and experience-level distribution with strict currency separation.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    sal_df = bundle.get("gold_salary_benchmarks")
    sen_df = bundle.get("gold_seniority_distribution")

    if sal_df.empty or "currency" not in sal_df.columns:
        st.warning("Salary benchmarks dataset is currently empty or unavailable.")
        return

    # Currency selection (Strict separation)
    available_currencies = sorted(sal_df["currency"].dropna().unique().tolist())
    if not available_currencies:
        st.warning("No currency data available in salary benchmarks.")
        return

    default_curr = "EUR" if "EUR" in available_currencies else available_currencies[0]

    fc1, fc2 = st.columns([2, 4])
    with fc1:
        selected_curr = st.selectbox(
            "Select Currency (Strict Boundary)",
            options=available_currencies,
            index=available_currencies.index(default_curr),
            help="Currency conversion mixing is strictly prohibited to preserve analytical fidelity.",
        )

    # Filter benchmarks
    filtered_sal = filter_salary_benchmarks(sal_df, currency=selected_curr)
    summary = compute_salary_benchmarks_summary(bundle.datasets, currency=selected_curr)

    # Transparency Warning Callout
    sample_size = summary.get("sample_size", 0)
    st.warning(
        f"⚠️ **Sample Size Transparency:** Benchmark figures in **{selected_curr}** reflect a sample of "
        f"**{sample_size}** disclosed compensation postings. Many European and global tech postings omit public "
        f"salary bands; interpret seniority ranges as representative rather than exhaustive."
    )

    # Metrics Row
    m1, m2, m3, m4 = st.columns(4)
    with m1:
        render_kpi_card("Sample Size", f"{sample_size:,}", f"Disclosed Roles ({selected_curr})")
    with m2:
        avg_min_str = f"{summary.get('avg_min', 0):,.0f} {selected_curr}" if summary.get("avg_min") else "N/A"
        render_kpi_card("Avg Base Min", avg_min_str, "Benchmark Lower Band")
    with m3:
        avg_max_str = f"{summary.get('avg_max', 0):,.0f} {selected_curr}" if summary.get("avg_max") else "N/A"
        render_kpi_card("Avg Base Max", avg_max_str, "Benchmark Upper Band")
    with m4:
        med_str = f"{summary.get('median', 0):,.0f} {selected_curr}" if summary.get("median") else "N/A"
        render_kpi_card("Median Salary", med_str, "Market Midpoint")

    # Visualizations Row
    v1, v2 = st.columns([3, 2])
    with v1:
        st.plotly_chart(
            render_salary_benchmarks_chart(filtered_sal, currency=selected_curr),
            use_container_width=True,
        )
    with v2:
        st.plotly_chart(
            render_seniority_distribution_chart(sen_df),
            use_container_width=True,
        )

    # Detailed Table
    render_styled_table(
        filtered_sal,
        title=f"Compensation Ranges by Seniority ({selected_curr})",
        dataset_name="gold_salary_benchmarks",
        generation_id=bundle.generation_id,
    )


if __name__ == "__main__":
    st.set_page_config(page_title="Salary Intelligence - JobMarket Intelligence", page_icon="💰", layout="wide")
    from dashboard.app import get_cached_data_bundle, inject_custom_styles
    from dashboard.components.navigation import render_sidebar_navigation
    from dashboard.components.status import render_lakehouse_status_bar

    inject_custom_styles()
    selected_page_key, selected_mode = render_sidebar_navigation()
    bundle = get_cached_data_bundle(selected_mode)
    render_lakehouse_status_bar(bundle)
    render_page(bundle)

