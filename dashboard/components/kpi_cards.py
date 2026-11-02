"""
dashboard/components/kpi_cards.py

Styled KPI Metric Cards rendered via HTML/CSS or Streamlit metric components.
Ensures responsive layouts, dark lakehouse palette, and clean numerical formatting.
"""
from typing import Any, Optional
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
    badge_type in ['info', 'fresh', 'aging', 'stale']
    """
    badge_html = ""
    if badge:
        cls_name = f"status-badge-{badge_type}" if badge_type in ["fresh", "aging", "stale"] else "status-badge-info"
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

