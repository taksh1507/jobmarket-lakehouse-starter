"""
dashboard/components/navigation.py

Sidebar navigation and application control panel for JobMarket Intelligence.
Handles page routing, data mode switching, and lakehouse pipeline metadata display.
"""
import os
from pathlib import Path
import sys
from typing import Tuple

# Ensure repository root is in sys.path
_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

# pyrefly: ignore[missing-import]
import streamlit as st

from dashboard.config import APP_ATTRIBUTION, APP_SUBTITLE, APP_TITLE, APP_VERSION, PAGES


def render_sidebar_navigation() -> Tuple[str, str]:
    """
    Render sidebar navigation controls.
    Returns:
        Tuple of (selected_page_key, selected_data_mode)
    """
    with st.sidebar:
        st.markdown(f"## 🌐 {APP_TITLE}")
        st.caption(f"{APP_SUBTITLE}")
        st.divider()

        # Data Mode Selector
        st.markdown("#### ⚙️ Data Engine")
        mode_options = {
            "local": "📁 Local Cache / Lakehouse",
            "demo": "🧪 Synthetic Demo Mode",
        }
        current_mode = st.session_state.get("selected_data_mode", "local")
        mode_idx = 0 if current_mode == "local" else 1

        selected_mode_label = st.radio(
            "Select Data Mode",
            options=list(mode_options.values()),
            index=mode_idx,
            label_visibility="collapsed",
        )
        selected_mode = "local" if selected_mode_label == mode_options["local"] else "demo"
        st.session_state["selected_data_mode"] = selected_mode

        st.divider()

        # Page Navigation
        st.markdown("#### 🧭 Analytics Views")
        page_keys = list(PAGES.keys())
        page_labels = [f"{PAGES[k]['icon']}  {PAGES[k]['title']}" for k in page_keys]

        # Read or default active page
        active_page = st.session_state.get("active_page", page_keys[0])
        default_idx = page_keys.index(active_page) if active_page in page_keys else 0

        selected_label = st.radio(
            "Navigation",
            options=page_labels,
            index=default_idx,
            label_visibility="collapsed",
        )
        selected_page_key = page_keys[page_labels.index(selected_label)]
        st.session_state["active_page"] = selected_page_key

        st.divider()

        # Cache control
        if st.button("🔄 Reload Data Cache", use_container_width=True):
            st.cache_data.clear()
            st.rerun()

        # Link to the REST API serving the same gold marts (optional)
        api_url = os.getenv("JOBMARKET_API_URL", "").rstrip("/")
        if api_url.startswith(("http://", "https://")):
            st.markdown(f"[🔌 REST API docs]({api_url}/docs)")

        # Sidebar Footer
        st.markdown(
            f"""
            <div style="font-size: 0.75rem; color: #64748B; margin-top: 30px;">
                <strong>{APP_VERSION}</strong><br>
                {APP_ATTRIBUTION}<br>
                <span>Zero Athena Cost • Local DuckDB/Arrow Engine</span>
            </div>
            """,
            unsafe_allow_html=True,
        )

    return selected_page_key, selected_mode

