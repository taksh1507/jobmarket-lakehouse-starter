"""
dashboard/app.py

Main entrypoint for the JobMarket Intelligence interactive analytics dashboard.
Configures layout, loads custom Lakehouse theme, manages data caching, and routes views.
"""
import sys
from pathlib import Path

# Ensure project root is in sys.path
_PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

import streamlit as st

from dashboard.components.navigation import render_sidebar_navigation
from dashboard.components.status import render_data_source_banner, render_lakehouse_status_bar
from dashboard.config import APP_TITLE
from dashboard.data.loader import DataBundle, load_dashboard_data
from dashboard.pages import (
    companies,
    data_quality,
    geography,
    hiring_trends,
    overview,
    platform_health,
    salaries,
    skills,
    sources,
)

# 1. Page Configuration
st.set_page_config(
    page_title=APP_TITLE,
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)


# 2. Inject Custom Dark Theme CSS
def inject_custom_styles() -> None:
    css_path = Path(__file__).parent / "styles" / "theme.css"
    if css_path.exists():
        with open(css_path, "r", encoding="utf-8") as f:
            css_content = f.read()
        st.markdown(f"<style>{css_content}</style>", unsafe_allow_html=True)


inject_custom_styles()


# 3. Cached Data Loader
@st.cache_data(ttl=300, show_spinner="Loading Lakehouse Gold Marts...")
def get_cached_data_bundle(mode: str) -> DataBundle:
    """Load and validate Gold datasets with in-memory caching."""
    return load_dashboard_data(mode=mode)


# 4. Main Application Controller
def main() -> None:
    # Sidebar navigation & controls
    selected_page_key, selected_mode = render_sidebar_navigation()

    # Load data bundle according to selected mode
    try:
        bundle = get_cached_data_bundle(selected_mode)
    except Exception as e:
        st.error(f"Failed to load dataset bundle: {e}")
        st.info("Engaging fallback synthetic demo fixtures.")
        bundle = load_dashboard_data(mode="demo")

    # Header Status Bar
    render_lakehouse_status_bar(bundle)
    render_data_source_banner(bundle)

    # Page Router Dispatch
    PAGE_ROUTER = {
        "overview": overview.render_page,
        "hiring_trends": hiring_trends.render_page,
        "skills": skills.render_page,
        "companies": companies.render_page,
        "salaries": salaries.render_page,
        "geography": geography.render_page,
        "sources": sources.render_page,
        "data_quality": data_quality.render_page,
        "platform_health": platform_health.render_page,
    }

    render_fn = PAGE_ROUTER.get(selected_page_key, overview.render_page)
    try:
        render_fn(bundle)
    except Exception as e:
        st.error(f"An error occurred while rendering view '{selected_page_key}': {e}")
        st.exception(e)


if __name__ == "__main__":
    main()

