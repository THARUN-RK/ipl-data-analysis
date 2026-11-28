"""Data Quality page: before/after wrangling audit, outliers, and sanity checks."""

from __future__ import annotations

from typing import Any, Dict, List

import pandas as pd
import streamlit as st

from dashboard.components import render_kpi_row, render_page_header, render_styled_table
from src.data_wrangling import compute_sanity_checks


def _missing_to_df(before: Dict[str, Any], after: Dict[str, Any]) -> pd.DataFrame:
    """Combine before/after missing-value dicts into a comparison DataFrame."""
    cols = sorted(set(before.keys()) | set(after.keys()))
    rows = []
    for col in cols:
        b = before.get(col, {"missing_count": 0, "missing_pct": 0.0})
        a = after.get(col, {"missing_count": 0, "missing_pct": 0.0})
        rows.append(
            {
                "column": col,
                "missing_before": b["missing_count"],
                "pct_before": b["missing_pct"],
                "missing_after": a["missing_count"],
                "pct_after": a["missing_pct"],
            }
        )
    return pd.DataFrame(rows)


def render(
    matches_df: pd.DataFrame,
    wrangled_df: pd.DataFrame,
    quality_report: Dict[str, Any],
    active_filters: List[str],
    **_kwargs,
) -> None:
    """Render Data Wrangling Before/After Audit & Sanity Checks."""
    render_page_header(
        title="Data Quality & Wrangling Audit",
        description="Before-and-after cleaning metrics, missing-value resolution, IQR outlier audit, and official sanity checks.",
        active_filters=active_filters,
    )

    m_audit = quality_report.get("matches", {})
    d_audit = quality_report.get("deliveries", {})
    sanity = compute_sanity_checks(matches_df, wrangled_df)

    render_kpi_row(
        [
            {"icon": "📄", "label": "Matches Shape", "value": f"{m_audit.get('clean_shape', [0,0])[0]:,} × {m_audit.get('clean_shape', [0,0])[1]}", "caption": f"Dups removed: {m_audit.get('duplicates_removed', 0)}"},
            {"icon": "⚾", "label": "Deliveries Shape", "value": f"{d_audit.get('clean_shape', [0,0])[0]:,} × {d_audit.get('clean_shape', [0,0])[1]}", "caption": f"Dups removed: {d_audit.get('duplicates_removed', 0)}"},
            {"icon": "👑", "label": "Sanity: Top Scorer", "value": sanity["top_run_scorer"], "caption": f"{sanity['top_run_scorer_runs']:,} runs"},
            {"icon": "🎯", "label": "Sanity: Top Bowler", "value": sanity["top_wicket_taker"], "caption": f"{sanity['top_wicket_taker_wickets']} wickets"},
        ]
    )

    st.markdown("---")
    tab_miss, tab_out, tab_rules = st.tabs(
        ["🩹 Missing Values (Before vs After)", "📊 IQR Outlier Audit", "📋 Cricket & Cleaning Rules"]
    )

    with tab_miss:
        c1, c2 = st.columns(2)
        with c1:
            st.markdown("#### `matches.csv` Missing Values")
            render_styled_table(
                _missing_to_df(m_audit.get("missing_before", {}), m_audit.get("missing_after", {})),
                download_filename="matches_missing_audit.csv",
                key_prefix="dq_m",
            )
        with c2:
            st.markdown("#### `deliveries.csv` Missing Values")
            render_styled_table(
                _missing_to_df(d_audit.get("missing_before", {}), d_audit.get("missing_after", {})),
                download_filename="deliveries_missing_audit.csv",
                key_prefix="dq_d",
            )

    with tab_out:
        iqr_info = d_audit.get("iqr_ball_runs", {})
        st.json(iqr_info)
        st.info(
            "Outlier Policy: Ball-level runs above Q3 + 1.5×IQR (e.g., 4s, 6s, no-ball boundaries) "
            "and high individual innings scores are flagged via `is_run_outlier_iqr` but **retained** "
            "because they are genuine cricket achievements.",
            icon="✅",
        )

    with tab_rules:
        st.json(sanity)
