"""Dataset Preview page: interactive filtered data explorer and CSV export."""

from __future__ import annotations

from typing import List

import pandas as pd
import streamlit as st

from dashboard.components import render_empty_state, render_page_header, render_styled_table


def render(
    matches_f: pd.DataFrame,
    wrangled_f: pd.DataFrame,
    active_filters: List[str],
    **_kwargs,
) -> None:
    """Render filtered Matches, Wrangled Deliveries, and Descriptive Statistics."""
    render_page_header(
        title="Dataset Preview & Export",
        description="Inspect the cleaned, wrangled datasets under active filters and export slices as CSV.",
        active_filters=active_filters,
    )

    if matches_f.empty:
        render_empty_state()
        return

    n_rows = st.slider("Preview Row Limit", min_value=25, max_value=500, value=100, step=25)
    tab_m, tab_d, tab_desc = st.tabs(["🏟️ Matches", "⚾ Wrangled Deliveries", "📈 Summary Statistics"])

    with tab_m:
        render_styled_table(matches_f.head(n_rows), download_filename="filtered_matches.csv", key_prefix="prev_m")
    with tab_d:
        render_styled_table(wrangled_f.head(n_rows), download_filename="filtered_deliveries_sample.csv", key_prefix="prev_d")
    with tab_desc:
        st.markdown("#### Numeric Summary (`matches_f.describe()`)")
        st.dataframe(matches_f.describe().T, use_container_width=True)
        st.markdown("#### Numeric Summary (`wrangled_f.describe()`)")
        st.dataframe(wrangled_f.describe().T, use_container_width=True)
