"""
dashboard/components/kpi_cards.py

Styled KPI Metric Cards rendered via HTML/CSS or Streamlit metric components.
Ensures responsive layouts, dark lakehouse palette, and clean numerical formatting.
"""
from pathlib import Path
import sys
from typing import Any, Optional

# Ensure repository root is in sys.path
_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

# pyrefly: ignore[missing-import]
import streamlit as st


def render_kpi_card(
    title: str,
    value: Any,
    subtitle: Optional[str] = None,
    badge: Optional[str] = None,
    badge_type: str = "info"
) -> None:
    """
    Render a single styled KPI card.
    badge_type supports ['info', 'fresh', 'aging', 'stale', 'healthy', 'warning', 'critical']
    """
    badge_html = ""
    if badge:
        bt = str(badge_type).lower()
        if bt in ["fresh", "healthy", "pass", "success", "ok"]:
            cls_name = "status-badge-fresh"
        elif bt in ["aging", "warning", "warn"]:
            cls_name = "status-badge-aging"
        elif bt in ["stale", "critical", "fail", "error"]:
            cls_name = "status-badge-stale"
        else:
            cls_name = "status-badge-info"
        badge_html = f'<div style="margin-top: 6px;"><span class="{cls_name}">{badge}</span></div>'

    sub_html = f'<div class="kpi-subtitle">{subtitle}</div>' if subtitle else ""

    card_html = f"""
    <div class="kpi-card">
        <div class="kpi-title">{title}</div>
        <div class="kpi-value">{value}</div>
        {sub_html}
        {badge_html}
    </div>
    """
    st.markdown(card_html, unsafe_allow_html=True)

