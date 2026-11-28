"""Match Analysis page: winning margins, high-scoring thrillers, venues, and seasons."""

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
from src.config import COLORBLIND_PALETTE
from src.data_mining import compute_match_stats


def render(
    matches_f: pd.DataFrame,
    wrangled_f: pd.DataFrame,
    active_filters: List[str],
    **_kwargs,
) -> None:
    """Render Match & Venue Analysis tabs."""
    render_page_header(
        title="Match & Venue Analysis",
        description="Explore winning margins, highest-scoring matches, stadium chase biases, and season-wise winners.",
        active_filters=active_filters,
    )

    if matches_f.empty or wrangled_f.empty:
        render_empty_state()
        return

    m_stats = compute_match_stats(matches_f, wrangled_f)
    tabs = st.tabs(
        [
            "🏟️ Venue Analysis",
            "🔥 Highest-Scoring Matches",
            "📏 Winning Margins",
            "📅 Season Summary",
        ]
    )

    with tabs[0]:
        v_df = m_stats["venue_stats"].head(15)
        if not v_df.empty:
            fig_v = px.bar(
                v_df.sort_values("matches", ascending=True),
                x="matches",
                y="venue",
                orientation="h",
                color="avg_first_innings",
                color_continuous_scale="Blues",
                hover_data=["avg_first_innings", "chase_win_pct"],
            )
            apply_ipl_plotly_theme(fig_v, "Top 15 Venues by Matches & Avg 1st-Innings Score", "Matches Played", "Venue", show_legend=False)
            top_v = v_df.iloc[0]
            render_chart_with_insight(
                fig_v,
                f"{top_v['venue']} hosted the most matches ({int(top_v['matches'])}) with an average 1st-innings score of {top_v['avg_first_innings']:.1f} and {top_v['chase_win_pct']:.1f}% chase win rate.",
                key="match_venue_bar",
            )
            render_styled_table(m_stats["venue_stats"], download_filename="venue_stats.csv", key_prefix="venue_tbl")

    with tabs[1]:
        hs_df = m_stats["highest_scoring_matches"]
        if not hs_df.empty:
            hs_plot = hs_df.copy()
            hs_plot["fixture"] = hs_plot["team1"] + " vs " + hs_plot["team2"] + " (" + hs_plot["season_year"].astype(str) + ")"
            fig_hs = px.bar(
                hs_plot.sort_values("total_match_runs", ascending=True),
                x="total_match_runs",
                y="fixture",
                orientation="h",
                text="total_match_runs",
                color_discrete_sequence=[COLORBLIND_PALETTE[5]],
            )
            apply_ipl_plotly_theme(fig_hs, "Top 15 Highest-Scoring Matches", "Combined Match Runs", "Fixture", show_legend=False)
            top_m = hs_df.iloc[0]
            render_chart_with_insight(
                fig_hs,
                f"Highest aggregate: {int(top_m['total_match_runs'])} runs in {top_m['team1']} vs {top_m['team2']} ({int(top_m['season_year'])}), won by {top_m['winner']}.",
                key="match_hs_bar",
            )
            render_styled_table(hs_df, download_filename="highest_scoring_matches.csv", key_prefix="hs_match_tbl")

    with tabs[2]:
        decided = matches_f[~matches_f["is_no_result"]].copy()
        margin_col = "result_margin" if "result_margin" in decided.columns else None
        if margin_col:
            runs_m = decided[decided["result"] == "runs"]
            wkts_m = decided[decided["result"] == "wickets"]
            c1, c2 = st.columns(2)
            with c1:
                if not runs_m.empty:
                    fig_r = px.histogram(runs_m, x=margin_col, nbins=25, color_discrete_sequence=[COLORBLIND_PALETTE[0]])
                    apply_ipl_plotly_theme(fig_r, "Winning Margin Distribution (By Runs)", "Runs Margin", "Matches", show_legend=False)
                    render_chart_with_insight(fig_r, f"Median victory margin defending a target is {runs_m[margin_col].median():.0f} runs.", key="margin_runs")
            with c2:
                if not wkts_m.empty:
                    fig_w = px.histogram(wkts_m, x=margin_col, nbins=10, color_discrete_sequence=[COLORBLIND_PALETTE[2]])
                    apply_ipl_plotly_theme(fig_w, "Winning Margin Distribution (By Wickets)", "Wickets Margin", "Matches", show_legend=False)
                    render_chart_with_insight(fig_w, f"Most common chase victory margin is {int(wkts_m[margin_col].mode().iloc[0])} wickets.", key="margin_wkts")

    with tabs[3]:
        s_df = m_stats["season_summary"]
        fig_s = px.bar(s_df, x="season_year", y="matches", text="matches", color_discrete_sequence=[COLORBLIND_PALETTE[0]])
        apply_ipl_plotly_theme(fig_s, "Matches Played per Season", "Season", "Matches", show_legend=False)
        render_chart_with_insight(
            fig_s,
            f"Season match counts range from {int(s_df['matches'].min())} to {int(s_df['matches'].max())} matches.",
            key="match_season_bar",
        )
        render_styled_table(m_stats["season_winners"], download_filename="season_winners.csv", key_prefix="sw_tbl")
