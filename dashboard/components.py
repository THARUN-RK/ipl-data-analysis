"""Reusable Streamlit UI components for the IPL Data Analysis dashboard."""

from __future__ import annotations

import html
from typing import Any, Dict, List, Optional

import pandas as pd
import plotly.graph_objects as go
import streamlit as st


def render_page_header(
    title: str,
    description: str,
    active_filters: Optional[List[str]] = None,
) -> None:
    """Render consistent page title, one-line description, and active-filter chips."""
    chips_html = ""
    if active_filters:
        chips = "".join(
            f'<span class="ipl-chip">{html.escape(f)}</span>' for f in active_filters
        )
        chips_html = f'<div class="ipl-chip-row">{chips}</div>'

    st.markdown(
        f"""
        <div class="ipl-page-header">
            <div class="ipl-page-title">{html.escape(title)}</div>
            <div class="ipl-page-desc">{html.escape(description)}</div>
            {chips_html}
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_kpi_row(kpis: List[Dict[str, str]]) -> None:
    """Render a responsive row of KPI cards with icon, value, caption, and optional help."""
    if not kpis:
        return
    cols = st.columns(len(kpis))
    for col, item in zip(cols, kpis):
        icon = item.get("icon", "📊")
        label = html.escape(str(item.get("label", "")))
        value = html.escape(str(item.get("value", "")))
        caption = html.escape(str(item.get("caption", "")))
        help_text = item.get("help", "")
        with col:
            st.markdown(
                f"""
                <div class="ipl-kpi-card" title="{html.escape(help_text)}">
                    <div class="ipl-kpi-label">{icon} {label}</div>
                    <div class="ipl-kpi-value">{value}</div>
                    <div class="ipl-kpi-caption">{caption}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )


def render_insight_caption(text: str) -> None:
    """Render a data-computed insight callout beneath a chart."""
    st.markdown(
        f'<div class="ipl-insight-box"><strong>Insight:</strong> {html.escape(text)}</div>',
        unsafe_allow_html=True,
    )


def render_chart_with_insight(
    fig: go.Figure,
    insight_text: str,
    key: Optional[str] = None,
) -> None:
    """Display a responsive Plotly chart followed by its computed insight caption."""
    st.plotly_chart(fig, use_container_width=True, key=key)
    render_insight_caption(insight_text)


def render_styled_table(
    df: pd.DataFrame,
    column_config: Optional[Dict[str, Any]] = None,
    download_filename: Optional[str] = None,
    key_prefix: str = "table",
) -> None:
    """Render a sortable st.dataframe with column_config and optional CSV download."""
    if df.empty:
        st.info("No records match the current filter selection.")
        return

    st.dataframe(
        df,
        use_container_width=True,
        hide_index=True,
        column_config=column_config or {},
    )
    if download_filename:
        csv_bytes = df.to_csv(index=False).encode("utf-8")
        st.download_button(
            label=f"⬇️ Download {download_filename}",
            data=csv_bytes,
            file_name=download_filename,
            mime="text/csv",
            key=f"dl_{key_prefix}_{download_filename}",
        )


def render_empty_state(
    message: str = "No matches or deliveries match the selected filters. Try widening the season range or resetting filters.",
) -> None:
    """Display a friendly info banner when filters yield zero rows."""
    st.warning(message, icon="⚠️")
