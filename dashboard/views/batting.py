"""Batting Analytics page: leaderboards for runs, HS, averages, SR, 4s, and 6s."""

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
from src.config import COLORBLIND_PALETTE, DEFAULT_MIN_BALLS_BATTING, DEFAULT_MIN_RUNS_BATTING
from src.data_mining import get_top_batting_tables


def render(
    wrangled_f: pd.DataFrame,
    active_filters: List[str],
    min_runs: int = DEFAULT_MIN_RUNS_BATTING,
    min_balls: int = DEFAULT_MIN_BALLS_BATTING,
    **_kwargs,
) -> None:
    """Render Batting Analytics tabs with interactive charts and formatted tables."""
    render_page_header(
        title="Batting Analytics",
        description=f"Cricket-rule compliant batting leaderboards (thresholds: ≥{min_runs} runs for Avg, ≥{min_balls} balls for SR).",
        active_filters=active_filters,
    )

    if wrangled_f.empty:
        render_empty_state()
        return

    tables = get_top_batting_tables(wrangled_f, min_runs=min_runs, min_balls=min_balls, top_n=10)

    tabs = st.tabs(
        [
            "🏅 Top Run Scorers",
            "💯 Highest Scores",
            "⚖️ Best Averages",
            "⚡ Highest Strike Rates",
            "💥 Most 4s & 6s",
        ]
    )

    bat_col_cfg = {
        "runs": st.column_config.NumberColumn("Runs", format="%d"),
        "balls": st.column_config.NumberColumn("Balls", format="%d"),
        "average": st.column_config.NumberColumn("Average", format="%.2f"),
        "strike_rate": st.column_config.NumberColumn("Strike Rate", format="%.2f"),
        "boundary_pct": st.column_config.NumberColumn("Boundary %", format="%.1f%%"),
    }

    with tabs[0]:
        df = tables["top_scorers"]
        if not df.empty:
            fig = px.bar(
                df.sort_values("runs", ascending=True),
                x="runs",
                y="batter",
                orientation="h",
                text="runs",
                color_discrete_sequence=[COLORBLIND_PALETTE[0]],
            )
            apply_ipl_plotly_theme(fig, "Top 10 Run Scorers", "Total Runs", "Batter", show_legend=False)
            render_chart_with_insight(
                fig,
                f"{df.iloc[0]['batter']} tops the chart with {int(df.iloc[0]['runs']):,} runs at a strike rate of {df.iloc[0]['strike_rate']:.1f}.",
                key="bat_top_runs",
            )
            render_styled_table(df, bat_col_cfg, "top_run_scorers.csv", "bat_runs")

    with tabs[1]:
        df = tables["highest_scores"]
        if not df.empty:
            df_plot = df.copy()
            df_plot["label"] = df_plot["batter"] + " (" + df_plot["season_year"].astype(str) + ")"
            fig = px.bar(
                df_plot.sort_values("runs", ascending=True),
                x="runs",
                y="label",
                orientation="h",
                text="runs",
                hover_data=["batting_team", "bowling_team", "balls", "strike_rate"],
                color_discrete_sequence=[COLORBLIND_PALETTE[1]],
            )
            apply_ipl_plotly_theme(fig, "Top 10 Highest Individual Scores", "Runs in Innings", "Batter (Season)", show_legend=False)
            render_chart_with_insight(
                fig,
                f"Highest individual score: {df.iloc[0]['batter']} scored {int(df.iloc[0]['runs'])} off {int(df.iloc[0]['balls'])} balls vs {df.iloc[0]['bowling_team']}.",
                key="bat_hs",
            )
            render_styled_table(df, bat_col_cfg, "highest_scores.csv", "bat_hs")

    with tabs[2]:
        df = tables["best_averages"]
        if df.empty:
            st.info(f"No batters meet the minimum {min_runs} runs threshold in this filter.")
        else:
            fig = px.bar(
                df.sort_values("average", ascending=True),
                x="average",
                y="batter",
                orientation="h",
                text="average",
                color_discrete_sequence=[COLORBLIND_PALETTE[2]],
            )
            apply_ipl_plotly_theme(fig, f"Best Batting Averages (≥ {min_runs} Runs)", "Batting Average (Runs / Dismissals)", "Batter", show_legend=False)
            render_chart_with_insight(
                fig,
                f"{df.iloc[0]['batter']} holds the highest average ({df.iloc[0]['average']:.2f}) across {int(df.iloc[0]['innings'])} innings.",
                key="bat_avg",
            )
            render_styled_table(df, bat_col_cfg, "best_batting_averages.csv", "bat_avg")

    with tabs[3]:
        df = tables["highest_sr"]
        if df.empty:
            st.info(f"No batters meet the minimum {min_balls} balls faced threshold in this filter.")
        else:
            fig = px.bar(
                df.sort_values("strike_rate", ascending=True),
                x="strike_rate",
                y="batter",
                orientation="h",
                text="strike_rate",
                color_discrete_sequence=[COLORBLIND_PALETTE[5]],
            )
            apply_ipl_plotly_theme(fig, f"Highest Strike Rates (≥ {min_balls} Balls)", "Strike Rate", "Batter", show_legend=False)
            render_chart_with_insight(
                fig,
                f"{df.iloc[0]['batter']} leads strike rate at {df.iloc[0]['strike_rate']:.2f} with {df.iloc[0]['boundary_pct']:.1f}% runs from boundaries.",
                key="bat_sr",
            )
            render_styled_table(df, bat_col_cfg, "highest_strike_rates.csv", "bat_sr")

    with tabs[4]:
        c1, c2 = st.columns(2)
        with c1:
            df4 = tables["most_fours"]
            if not df4.empty:
                fig4 = px.bar(df4.sort_values("fours", ascending=True), x="fours", y="batter", orientation="h", text="fours", color_discrete_sequence=[COLORBLIND_PALETTE[4]])
                apply_ipl_plotly_theme(fig4, "Most Fours (4s)", "Count of 4s", "Batter", show_legend=False)
                render_chart_with_insight(fig4, f"{df4.iloc[0]['batter']} leads with {int(df4.iloc[0]['fours']):,} fours.", key="bat_4s")
                render_styled_table(df4[["batter", "fours", "runs", "strike_rate"]], bat_col_cfg, "most_fours.csv", "bat_4s")
        with c2:
            df6 = tables["most_sixes"]
            if not df6.empty:
                fig6 = px.bar(df6.sort_values("sixes", ascending=True), x="sixes", y="batter", orientation="h", text="sixes", color_discrete_sequence=[COLORBLIND_PALETTE[3]])
                apply_ipl_plotly_theme(fig6, "Most Sixes (6s)", "Count of 6s", "Batter", show_legend=False)
                render_chart_with_insight(fig6, f"{df6.iloc[0]['batter']} leads with {int(df6.iloc[0]['sixes']):,} sixes.", key="bat_6s")
                render_styled_table(df6[["batter", "sixes", "runs", "strike_rate"]], bat_col_cfg, "most_sixes.csv", "bat_6s")
