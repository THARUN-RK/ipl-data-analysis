"""Bowling Analytics page: wickets, economy, best figures, and phase breakdown."""

from __future__ import annotations

from typing import List

import pandas as pd
import plotly.express as px
import streamlit as st

from dashboard.components import (
    render_chart_with_insight,
    render_empty_state,
    render_page_header,
    render_styled_table,
)
from dashboard.theme import apply_ipl_plotly_theme
from src.config import COLORBLIND_PALETTE, DEFAULT_MIN_OVERS_BOWLING
from src.data_mining import get_top_bowling_tables


def render(
    wrangled_f: pd.DataFrame,
    active_filters: List[str],
    min_overs: int = DEFAULT_MIN_OVERS_BOWLING,
    **_kwargs,
) -> None:
    """Render Bowling Analytics tabs with interactive charts and formatted tables."""
    render_page_header(
        title="Bowling Analytics",
        description=f"Bowler wickets (excluding run-outs) and economy (excluding byes/leg-byes; ≥{min_overs} overs threshold).",
        active_filters=active_filters,
    )

    if wrangled_f.empty:
        render_empty_state()
        return

    tables = get_top_bowling_tables(wrangled_f, min_overs=min_overs, top_n=10)
    tabs = st.tabs(["🎯 Most Wickets", "🛡️ Best Economy", "🔥 Best Match Figures", "⏱️ Phase Economy"])

    bowl_col_cfg = {
        "wickets": st.column_config.NumberColumn("Wickets", format="%d"),
        "overs": st.column_config.NumberColumn("Overs", format="%.1f"),
        "economy": st.column_config.NumberColumn("Economy", format="%.2f"),
        "average": st.column_config.NumberColumn("Average", format="%.2f"),
        "strike_rate": st.column_config.NumberColumn("Bowling SR", format="%.2f"),
    }

    with tabs[0]:
        df = tables["most_wickets"]
        if not df.empty:
            fig = px.bar(
                df.sort_values("wickets", ascending=True),
                x="wickets",
                y="bowler",
                orientation="h",
                text="wickets",
                color_discrete_sequence=[COLORBLIND_PALETTE[2]],
            )
            apply_ipl_plotly_theme(fig, "Top 10 Wicket Takers", "Bowler Wickets", "Bowler", show_legend=False)
            render_chart_with_insight(
                fig,
                f"{df.iloc[0]['bowler']} leads with {int(df.iloc[0]['wickets'])} wickets at an economy of {df.iloc[0]['economy']:.2f}.",
                key="bowl_wkts",
            )
            render_styled_table(df, bowl_col_cfg, "top_wicket_takers.csv", "bowl_wkts")

    with tabs[1]:
        df = tables["best_economy"]
        if df.empty:
            st.info(f"No bowlers meet the minimum {min_overs} overs threshold in this filter.")
        else:
            fig = px.bar(
                df.sort_values("economy", ascending=False),
                x="economy",
                y="bowler",
                orientation="h",
                text="economy",
                color_discrete_sequence=[COLORBLIND_PALETTE[0]],
            )
            apply_ipl_plotly_theme(fig, f"Best Economy Rates (≥ {min_overs} Overs)", "Economy Rate (Runs/Over)", "Bowler", show_legend=False)
            render_chart_with_insight(
                fig,
                f"{df.iloc[0]['bowler']} is the most economical bowler at {df.iloc[0]['economy']:.2f} RPO across {df.iloc[0]['overs']:.1f} overs.",
                key="bowl_econ",
            )
            render_styled_table(df, bowl_col_cfg, "best_economy_bowlers.csv", "bowl_econ")

    with tabs[2]:
        df = tables["best_figures"]
        if not df.empty:
            df_plot = df.copy()
            df_plot["label"] = df_plot["bowler"] + " (" + df_plot["figures"] + ")"
            fig = px.bar(
                df_plot.sort_values(["wickets", "runs_conceded"], ascending=[True, False]),
                x="wickets",
                y="label",
                orientation="h",
                text="figures",
                hover_data=["bowling_team", "batting_team", "season_year", "runs_conceded"],
                color_discrete_sequence=[COLORBLIND_PALETTE[5]],
            )
            apply_ipl_plotly_theme(fig, "Top 10 Best Single-Match Bowling Figures", "Wickets Taken", "Bowler (Figures)", show_legend=False)
            render_chart_with_insight(
                fig,
                f"Best single-match spell: {df.iloc[0]['bowler']} took {df.iloc[0]['figures']} vs {df.iloc[0]['batting_team']} ({int(df.iloc[0]['season_year'])}).",
                key="bowl_fig",
            )
            render_styled_table(df, bowl_col_cfg, "best_bowling_figures.csv", "bowl_fig")

    with tabs[3]:
        reg = wrangled_f[wrangled_f["is_super_over"] == 0]
        phase_df = (
            reg.groupby("match_phase", as_index=False)
            .agg(
                runs=("bowler_runs", "sum"),
                legal_balls=("is_legal_delivery", "sum"),
                wickets=("is_bowler_wicket", "sum"),
            )
        )
        phase_df["economy"] = (phase_df["runs"] / (phase_df["legal_balls"] / 6.0)).round(2)
        phase_order = ["Powerplay", "Middle", "Death"]
        phase_df["match_phase"] = pd.Categorical(phase_df["match_phase"], categories=phase_order, ordered=True)
        phase_df = phase_df.sort_values("match_phase")

        fig_p = px.bar(
            phase_df,
            x="match_phase",
            y="economy",
            text="economy",
            color="match_phase",
            color_discrete_sequence=COLORBLIND_PALETTE[:3],
        )
        apply_ipl_plotly_theme(fig_p, "Scoring Economy by Match Phase", "Match Phase", "Economy Rate (RPO)", show_legend=False)
        highest_phase = phase_df.loc[phase_df["economy"].idxmax()]
        render_chart_with_insight(
            fig_p,
            f"The {highest_phase['match_phase']} overs are the most expensive phase at {highest_phase['economy']:.2f} runs per over.",
            key="bowl_phase",
        )
