"""
dashboard/pages/platform_health.py

Platform Health & Observability Page: End-to-end lakehouse subsystem health,
Iceberg metadata integrity, source checkpoint status, active operational alerts,
and FinOps guardrails.
"""
from pathlib import Path
import sys

# Ensure repository root is in sys.path
_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

import pandas as pd
import streamlit as st

from dashboard.components.kpi_cards import render_kpi_card
from dashboard.components.tables import render_styled_table
from dashboard.data.loader import DataBundle
from monitoring.engine import MonitoringEngine
from monitoring.models import MonitoringSnapshot
from monitoring.reports.exporters import ReportExporter
from monitoring.severity import CheckStatus, MonitoringMode


@st.cache_data(ttl=60, show_spinner="Evaluating Platform Observability...")
def evaluate_monitoring_snapshot(mode_str: str) -> MonitoringSnapshot:
    """Run local monitoring engine and return fresh snapshot."""
    mode = MonitoringMode.DEMO if mode_str == "demo" else MonitoringMode.OFFLINE
    engine = MonitoringEngine(mode=mode)
    return engine.run()


def render_page(bundle: DataBundle) -> None:
    """Render Platform Health & Observability View."""
    st.markdown(
        """
        <div class="section-banner">
            <h2>🛰️ Platform Health & Observability</h2>
            <p>End-to-end Lakehouse subsystem telemetry, Iceberg snapshot lineage, checkpoint durability, and FinOps guardrails.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # Mode and Refresh Controls
    col_mode, col_btn = st.columns([3, 1])
    with col_mode:
        selected_eval_mode = st.radio(
            "Evaluation Profile",
            options=["Offline Local (Zero Cloud)", "Synthetic Demo Scenarios"],
            horizontal=True,
            index=0 if bundle.cache_mode != "demo" else 1,
            label_visibility="collapsed",
        )
    with col_btn:
        if st.button("🔄 Run Health Evaluation", use_container_width=True):
            st.cache_data.clear()
            st.rerun()

    eval_mode_key = "demo" if "Demo" in selected_eval_mode else "offline"
    snapshot = evaluate_monitoring_snapshot(eval_mode_key)
    summary = snapshot.summary

    # Overall Metrics Row
    m1, m2, m3, m4 = st.columns(4)
    with m1:
        st_badge = "PASS" if snapshot.overall_status == CheckStatus.HEALTHY else ("WARN" if snapshot.overall_status == CheckStatus.WARNING else "FAIL")
        b_type = "fresh" if st_badge == "PASS" else ("aging" if st_badge == "WARN" else "stale")
        render_kpi_card("System Health", snapshot.overall_status.value, "Worst-Case Subsystem Status", badge=st_badge, badge_type=b_type)
    with m2:
        render_kpi_card("Total Checks", f"{summary.total_checks}", f"{summary.healthy_count} Passed / {summary.warning_count} Warnings")
    with m3:
        crit_text = f"{summary.critical_alerts_count} Critical" if summary.critical_alerts_count > 0 else "0 Critical"
        render_kpi_card("Active Alerts", f"{summary.active_alerts_count}", crit_text)
    with m4:
        render_kpi_card("FinOps Cloud Spend", "$0.00", "0 Paid Athena Queries • Read-Only")

    st.markdown("<br>", unsafe_allow_html=True)

    # Subsystem Health Cards Grid
    st.markdown("### 🧩 Subsystem Operational Status")
    sub_cols = st.columns(4)
    comp_items = list(sorted(summary.component_statuses.items()))

    for idx, (comp, status_val) in enumerate(comp_items):
        target_col = sub_cols[idx % 4]
        with target_col:
            badge_t = "fresh" if status_val == CheckStatus.HEALTHY else ("aging" if status_val == CheckStatus.WARNING else "stale")
            render_kpi_card(
                f"{comp.upper()}",
                status_val.value,
                "Operational Check Rollup",
                badge=status_val.value,
                badge_type=badge_t,
            )

    st.divider()

    # Active Operational Alerts Section
    st.markdown("### 🚨 Active Operational Alerts")
    if snapshot.active_alerts:
        filter_sev = st.selectbox(
            "Filter Alerts by Severity",
            options=["ALL", "CRITICAL", "HIGH", "MEDIUM", "LOW"],
            index=0,
        )

        filtered_alerts = [
            a for a in snapshot.active_alerts
            if filter_sev == "ALL" or a.severity.value == filter_sev
        ]

        alert_rows = []
        for a in filtered_alerts:
            alert_rows.append({
                "Severity": a.severity.value,
                "Alert ID": a.alert_id,
                "Subsystem": a.component.upper(),
                "Description": a.description,
                "Impact": a.impact,
                "Recommended Action": a.recommended_action,
                "Seen": f"{a.occurrence_count}x",
            })

        st.dataframe(pd.DataFrame(alert_rows), use_container_width=True)
    else:
        st.success("✅ **Zero active operational alerts.** All Lakehouse invariants and safety guardrails are satisfied.")

    st.divider()

    # Observations Matrix
    st.markdown("### 📋 Subsystem Observation Telemetry")
    obs_rows = []
    for o in snapshot.observations:
        obs_rows.append({
            "Subsystem": o.component.upper(),
            "Check Name": o.check_name,
            "Status": o.status.value,
            "Message": o.message,
            "Latency (ms)": f"{o.duration_ms:.1f}" if o.duration_ms is not None else "-",
        })

    obs_df = pd.DataFrame(obs_rows)
    render_styled_table(
        obs_df,
        title="Subsystem Observability Matrix",
        dataset_name="platform_observations",
        generation_id=bundle.generation_id,
    )

    st.divider()

    # Export Local Diagnostic Reports
    st.markdown("### 📥 Local Report Exports")
    c_exp1, c_exp2 = st.columns(2)
    with c_exp1:
        json_str = snapshot.model_dump_json(indent=2)
        st.download_button(
            label="📄 Download Diagnostic Snapshot (JSON)",
            data=json_str,
            file_name=f"{snapshot.snapshot_id}.json",
            mime="application/json",
            use_container_width=True,
            key="btn_download_snapshot_json",
        )
    with c_exp2:
        exporter = ReportExporter()
        md_str = exporter.generate_markdown(snapshot)
        st.download_button(
            label="📝 Download Health Audit Report (Markdown)",
            data=md_str,
            file_name=f"{snapshot.snapshot_id}.md",
            mime="text/markdown",
            use_container_width=True,
            key="btn_download_audit_markdown",
        )


if __name__ == "__main__":
    st.set_page_config(page_title="Platform Health & Ops - JobMarket Intelligence", page_icon="🛰️", layout="wide")
    from dashboard.app import get_cached_data_bundle, inject_custom_styles
    from dashboard.components.navigation import render_sidebar_navigation
    from dashboard.components.status import render_lakehouse_status_bar

    inject_custom_styles()
    selected_page_key, selected_mode = render_sidebar_navigation()
    bundle = get_cached_data_bundle(selected_mode)
    render_lakehouse_status_bar(bundle)
    render_page(bundle)

