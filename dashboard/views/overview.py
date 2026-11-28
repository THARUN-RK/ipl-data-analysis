"""Overview page: KPI cards, season trends, toss split, and top franchises."""

from __future__ import annotations

from typing import List

import plotly.express as px
import plotly.graph_objects as go
import pandas as pd
import streamlit as st

from dashboard.components import (
    render_chart_with_insight,
    render_empty_state,
    render_kpi_row,
    render_page_header,
)
from dashboard.theme import apply_ipl_plotly_theme, get_team_color
from src.config import COLORBLIND_PALETTE, OUTPUTS_DIR
from src.data_mining import (
    compute_batting_stats,
    compute_match_stats,
    compute_team_stats,
    compute_toss_analysis,
)


def render(
    matches_f: pd.DataFrame,
    wrangled_f: pd.DataFrame,
    active_filters: List[str],
    **_kwargs,
) -> None:
    """Render the Overview dashboard page."""
    render_page_header(
        title="IPL Analytics Overview",
        description="High-level summary of matches, scoring trends, toss patterns, and franchise dominance.",
        active_filters=active_filters,
    )

    if matches_f.empty or wrangled_f.empty:
        render_empty_state()
        return

    reg = wrangled_f[wrangled_f["is_super_over"] == 0]
    bat_stats = compute_batting_stats(wrangled_f)
    top_scorer = bat_stats.iloc[0]["batter"] if not bat_stats.empty else "N/A"
    top_runs = int(bat_stats.iloc[0]["runs"]) if not bat_stats.empty else 0

    teams_count = int(pd.unique(pd.concat([matches_f["team1"], matches_f["team2"]])).size)
    total_runs = int(reg["total_runs"].sum())
    total_sixes = int(reg["is_six"].sum())

    render_kpi_row(
        [
            {
                "icon": "🏟️",
                "label": "Matches",
                "value": f"{matches_f['match_id'].nunique():,}",
                "caption": f"{int(matches_f['is_dls'].sum())} DLS | {int(matches_f['is_no_result'].sum())} NR",
                "help": "Unique IPL matches matching the active filters.",
            },
            {
                "icon": "📅",
                "label": "Seasons",
                "value": f"{matches_f['season_year'].nunique()}",
                "caption": f"{int(matches_f['season_year'].min())}–{int(matches_f['season_year'].max())}",
                "help": "Distinct IPL seasons in the filtered range.",
            },
            {
                "icon": "🛡️",
                "label": "Teams",
                "value": f"{teams_count}",
                "caption": "Standardized franchises",
                "help": "Unique franchises after merging historical renames.",
            },
            {
                "icon": "🏏",
                "label": "Total Runs",
                "value": f"{total_runs:,}",
                "caption": f"Avg {total_runs / max(matches_f['match_id'].nunique(), 1):.1f} / match",
                "help": "Total runs scored in regular innings (excludes Super Overs).",
            },
            {
                "icon": "💥",
                "label": "Sixes Hit",
                "value": f"{total_sixes:,}",
                "caption": f"{int(reg['is_four'].sum()):,} Fours",
                "help": "Total 6s hit across regular deliveries.",
            },
            {
                "icon": "👑",
                "label": "Top Run Scorer",
                "value": top_scorer,
                "caption": f"{top_runs:,} runs",
                "help": "Highest run-getter in the filtered selection.",
            },
        ]
    )

    st.markdown("---")
    match_stats = compute_match_stats(matches_f, wrangled_f)
    season_df = match_stats["season_summary"]
    team_df = compute_team_stats(matches_f)
    toss_res = compute_toss_analysis(matches_f)

    col1, col2 = st.columns([1.4, 1])
    with col1:
        fig_season = px.line(
            season_df,
            x="season_year",
            y="total_runs",
            markers=True,
            hover_data=["matches", "sixes", "fours"],
        )
        fig_season.update_traces(line_color=COLORBLIND_PALETTE[0], line_width=3, marker_size=8)
        apply_ipl_plotly_theme(
            fig_season,
            title="Season-Wise Total Runs Scored",
            xaxis_title="Season (Year)",
            yaxis_title="Total Runs",
            show_legend=False,
        )
        peak_row = season_df.loc[season_df["total_runs"].idxmax()]
        insight_s = (
            f"Peak scoring season in selection: {int(peak_row['season_year'])} with "
            f"{int(peak_row['total_runs']):,} runs across {int(peak_row['matches'])} matches "
            f"({int(peak_row['sixes']):,} sixes)."
        )
        render_chart_with_insight(fig_season, insight_s, key="ov_season_runs")

    with col2:
        dec_df = toss_res["decision_counts"]
        fig_toss = px.pie(
            dec_df,
            names="toss_decision",
            values="matches",
            hole=0.45,
            color_discrete_sequence=[COLORBLIND_PALETTE[0], COLORBLIND_PALETTE[1]],
        )
        fig_toss.update_traces(textposition="inside", textinfo="percent+label")
        apply_ipl_plotly_theme(
            fig_toss,
            title="Toss Decision Split (Field vs Bat)",
            show_legend=True,
        )
        top_dec = dec_df.sort_values("matches", ascending=False).iloc[0]
        insight_t = (
            f"Captains chose to '{top_dec['toss_decision']}' in "
            f"{(top_dec['matches'] / dec_df['matches'].sum()) * 100:.1f}% of decided matches; "
            f"overall toss-winner match win rate is {toss_res['overall_toss_win_pct']:.1f}%."
        )
        render_chart_with_insight(fig_toss, insight_t, key="ov_toss_pie")

    if not team_df.empty:
        top_teams = team_df.head(10).sort_values("wins", ascending=True)
        colors = [get_team_color(t, i) for i, t in enumerate(top_teams["team"])]
        fig_teams = go.Figure(
            go.Bar(
                x=top_teams["wins"],
                y=top_teams["team"],
                orientation="h",
                marker_color=colors,
                text=top_teams["wins"],
                textposition="outside",
                hovertemplate="<b>%{y}</b><br>Wins: %{x}<extra></extra>",
            )
        )
        apply_ipl_plotly_theme(
            fig_teams,
            title="Top Franchises by Total Wins",
            xaxis_title="Match Wins",
            yaxis_title="Franchise",
            show_legend=False,
        )
        leader = team_df.iloc[0]
        insight_tm = (
            f"{leader['team']} leads with {int(leader['wins'])} wins in "
            f"{int(leader['matches_played'])} matches ({leader['win_pct']:.1f}% win rate, "
            f"{int(leader['titles'])} title(s))."
        )
        render_chart_with_insight(fig_teams, insight_tm, key="ov_team_wins")

    # Optional download of generated static chart if present
    static_chart = OUTPUTS_DIR / "03_team_wins.png"
    if static_chart.exists():
        st.download_button(
            label="📥 Download Static Team Wins Chart (PNG)",
            data=static_chart.read_bytes(),
            file_name="03_team_wins.png",
            mime="image/png",
        )
