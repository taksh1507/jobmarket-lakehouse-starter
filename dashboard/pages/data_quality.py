"""
dashboard/pages/data_quality.py

Data Quality & Health Page: Automated validation reports, DQ score trends,
contract adherence, and generation manifest inspection.
"""
import sys
from pathlib import Path

# Ensure repository root is in sys.path
_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

import streamlit as st

from dashboard.components.charts import render_data_quality_trend_chart
from dashboard.components.kpi_cards import render_kpi_card
from dashboard.components.tables import render_styled_table
from dashboard.data.exports import metadata_to_json_str
from dashboard.data.loader import DataBundle
from dashboard.data.metrics import compute_quality_score_summary


def render_page(bundle: DataBundle) -> None:
    """Render Data Quality & Pipeline Health view."""
    st.markdown(
        """
        <div class="section-banner">
            <h2>🛡️ Data Quality & Pipeline Health</h2>
            <p>End-to-end lakehouse contract compliance, quality score trends, and generation manifest telemetry.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    dq_df = bundle.get("gold_data_quality_trends")
    summary = compute_quality_score_summary(bundle.datasets)

    # Metrics Row
    m1, m2, m3, m4 = st.columns(4)
    with m1:
        score_val = f"{summary.get('latest_score', 100.0):.1f}%"
        badge_type = "fresh" if summary.get("is_healthy", True) else "stale"
        render_kpi_card("Current Score", score_val, "DQ Contract Metric", badge="PASS" if summary["is_healthy"] else "FAIL", badge_type=badge_type)
    with m2:
        render_kpi_card("Historical Average", f"{summary.get('average_score', 100.0):.1f}%", "All Evaluated Pipelines")
    with m3:
        render_kpi_card("Evaluations Run", f"{summary.get('evaluations_count', 0)}", "Pipeline Executions")
    with m4:
        render_kpi_card("Threshold Pass Rate", f"{summary.get('pass_rate_pct', 100.0):.1f}%", ">= 75.0% Quality Floor")

    # Chart
    st.plotly_chart(render_data_quality_trend_chart(dq_df), use_container_width=True)

    # Local Data Validation Report Section
    st.markdown("### 📋 Local Cache Validation Audit")
    val_report = bundle.validation_report
    if val_report.is_valid:
        st.success(
            f"✅ **Contract Audit Passed:** All 10 Gold datasets successfully validated against schema contracts, "
            f"non-negativity bounds, salary minimum-maximum constraints, and source posting invariants."
        )
    else:
        st.error(f"❌ **Validation Issues Detected:** {len(val_report.errors)} errors encountered.")
        for err in val_report.errors:
            st.code(err, language="text")

    # Dataset Summary Table
    summary_data = []
    for ds_name, stats in val_report.dataset_summaries.items():
        summary_data.append({
            "Dataset": ds_name,
            "Row Count": stats.get("row_count", 0),
            "Columns Count": stats.get("col_count", 0),
            "Status": "PASSED" if stats.get("status") == "PASSED" else "FAILED",
        })

    import pandas as pd
    summary_df = pd.DataFrame(summary_data)
    render_styled_table(
        summary_df,
        title="10 Gold Datasets Health Matrix",
        dataset_name="validation_health_matrix",
        generation_id=bundle.generation_id,
        show_export=False,
    )

    # Generation Manifest Inspector (JSON Expander)
    st.markdown("### 🔍 Generation Manifest Inspector")
    with st.expander("Inspect Raw Lakehouse Manifest (`latest_generation.json`)", expanded=False):
        manifest_json = metadata_to_json_str(bundle.manifest)
        st.code(manifest_json, language="json")

        st.download_button(
            label="📥 Download Generation Manifest (JSON)",
            data=manifest_json,
            file_name=f"manifest_{bundle.generation_id}.json",
            mime="application/json",
            key="dl_manifest",
        )


if __name__ == "__main__":
    st.set_page_config(page_title="Data Quality - JobMarket Intelligence", page_icon="🛡️", layout="wide")
    from dashboard.app import get_cached_data_bundle, inject_custom_styles
    from dashboard.components.navigation import render_sidebar_navigation
    from dashboard.components.status import render_lakehouse_status_bar

    inject_custom_styles()
    selected_page_key, selected_mode = render_sidebar_navigation()
    bundle = get_cached_data_bundle(selected_mode)
    render_lakehouse_status_bar(bundle)
    render_page(bundle)

