"""
dashboard/components/tables.py

Reusable table presentation components with formatting, export buttons,
and pagination/search helpers.
"""
from pathlib import Path
import sys
from typing import Optional

# Ensure repository root is in sys.path
_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

import pandas as pd
# pyrefly: ignore[missing-import]
import streamlit as st

from dashboard.data.exports import dataframe_to_csv_bytes, generate_export_filename


def render_styled_table(
    df: pd.DataFrame,
    title: Optional[str] = None,
    dataset_name: str = "dataset",
    generation_id: str = "gen",
    max_height: int = 400,
    show_export: bool = True
) -> None:
    """
    Render a clean data table with optional export button.
    """
    if title:
        st.markdown(f"##### {title}")

    if df.empty:
        st.info("No records matching current criteria.")
        return

    # Table presentation
    st.dataframe(
        df,
        use_container_width=True,
        height=max_height,
        hide_index=True,
    )

    if show_export:
        csv_bytes = dataframe_to_csv_bytes(df)
        fname = generate_export_filename(dataset_name, generation_id, "csv")
        st.download_button(
            label=f"📥 Export {dataset_name} ({len(df)} rows CSV)",
            data=csv_bytes,
            file_name=fname,
            mime="text/csv",
            key=f"export_{dataset_name}_{title or 'table'}",
        )

