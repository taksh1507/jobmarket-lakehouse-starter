"""
dashboard/pages/hiring_trends.py

Hiring Trends Page: Longitudinal posting velocity, peak hiring dates,
and date-range filtering.
"""
import sys
from pathlib import Path

# Ensure repository root is in sys.path
_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from datetime import datetime
import pandas as pd
import streamlit as st

from dashboard.components.charts import render_hiring_trend_chart
from dashboard.components.kpi_cards import render_kpi_card
from dashboard.components.tables import render_styled_table
from dashboard.data.filters import filter_daily_trends
from dashboard.data.loader import DataBundle


def render_page(bundle: DataBundle) -> None:
    """Render Hiring Trends view."""
    st.markdown(
        """
        <div class="section-banner">
            <h2>📈 Hiring Trends & Velocity</h2>
            <p>Analyze daily job posting volumes, temporal patterns, and hiring acceleration over time.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    raw_df = bundle.get("gold_daily_hiring_trends")
    if raw_df.empty or "posting_date" not in raw_df.columns:
        st.warning("Daily hiring trends dataset is currently empty or unavailable.")
        return

    # Parse date range boundaries
    parsed_dates = pd.to_datetime(raw_df["posting_date"]).dt.date
    min_date = parsed_dates.min()
    max_date = parsed_dates.max()

    # Filter Controls
    col_filter1, col_filter2 = st.columns([2, 3])
    with col_filter1:
        date_range = st.date_input(
            "Select Date Range",
            value=(min_date, max_date),
            min_value=min_date,
            max_value=max_date,
            help="Filter daily postings by job publication date",
        )

    start_date = date_range[0] if isinstance(date_range, (list, tuple)) and len(date_range) > 0 else min_date
    end_date = date_range[1] if isinstance(date_range, (list, tuple)) and len(date_range) > 1 else max_date

    filtered_df = filter_daily_trends(raw_df, start_date=start_date, end_date=end_date)

    # Velocity Statistics
    if not filtered_df.empty:
        total_in_period = int(filtered_df["total_postings"].sum())
        days_active = len(filtered_df)
        avg_daily = round(total_in_period / max(1, days_active), 1)
        peak_row = filtered_df.sort_values(by="total_postings", ascending=False).iloc[0]
        peak_date = str(peak_row["posting_date"])
        peak_val = int(peak_row["total_postings"])

        s1, s2, s3, s4 = st.columns(4)
        with s1:
            render_kpi_card("Period Total", f"{total_in_period:,}", "Selected Window Postings")
        with s2:
            render_kpi_card("Daily Velocity", f"{avg_daily}", "Avg Postings / Day")
        with s3:
            render_kpi_card("Peak Volume", f"{peak_val}", f"Peak Date: {peak_date}")
        with s4:
            render_kpi_card("Active Days", f"{days_active}", "Posting Days Recorded")

    # Trend Chart
    st.plotly_chart(render_hiring_trend_chart(filtered_df), use_container_width=True)

    # Detailed Table
    render_styled_table(
        filtered_df,
        title="Daily Hiring Velocity Records",
        dataset_name="gold_daily_hiring_trends",
        generation_id=bundle.generation_id,
    )


if __name__ == "__main__":
    st.set_page_config(page_title="Hiring Trends - JobMarket Intelligence", page_icon="📈", layout="wide")
    from dashboard.app import get_cached_data_bundle, inject_custom_styles
    from dashboard.components.navigation import render_sidebar_navigation
    from dashboard.components.status import render_lakehouse_status_bar

    inject_custom_styles()
    selected_page_key, selected_mode = render_sidebar_navigation()
    bundle = get_cached_data_bundle(selected_mode)
    render_lakehouse_status_bar(bundle)
    render_page(bundle)

