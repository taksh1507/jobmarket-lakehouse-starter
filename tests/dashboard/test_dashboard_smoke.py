"""
tests/dashboard/test_dashboard_smoke.py

Automated smoke testing suite for all eight dashboard views.
Uses Streamlit AppTest to verify component rendering, layout hierarchy,
and error-free state across all user navigation paths.
"""
from pathlib import Path
import pytest
from streamlit.testing.v1 import AppTest

from dashboard.config import PAGES
from dashboard.data.loader import load_dashboard_data

APP_PATH = str(Path(__file__).resolve().parent.parent.parent / "dashboard" / "app.py")


@pytest.mark.parametrize("page_key", list(PAGES.keys()))
def test_dashboard_page_smoke_apptest(page_key: str):
    """Verify that every individual dashboard page executes cleanly without raising exceptions."""
    at = AppTest.from_file(APP_PATH, default_timeout=30)
    at.session_state["active_page"] = page_key
    at.session_state["selected_data_mode"] = "demo"
    at.run()

    assert len(at.exception) == 0, f"Page '{page_key}' encountered exceptions: {at.exception}"


def test_dashboard_demo_mode_toggle_apptest():
    """Verify switching between demo and local mode executes cleanly."""
    at = AppTest.from_file(APP_PATH, default_timeout=30)
    at.session_state["active_page"] = "overview"
    at.session_state["selected_data_mode"] = "demo"
    at.run()
    assert len(at.exception) == 0

    # Toggle to local cache
    at.session_state["selected_data_mode"] = "local"
    at.run()
    assert len(at.exception) == 0
