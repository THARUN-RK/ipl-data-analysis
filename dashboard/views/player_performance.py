"""Player Performance page: searchable player profile & Head-to-Head radar comparison."""

from __future__ import annotations

from typing import List

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from dashboard.components import (
    render_chart_with_insight,
    render_empty_state,
    render_kpi_row,
    render_page_header,
)
from dashboard.theme import apply_ipl_plotly_theme, get_team_color
from src.config import COLORBLIND_PALETTE
from src.data_mining import compute_batting_stats, compute_bowling_stats, compute_team_stats


def _normalize_radar(values: List[float], max_vals: List[float]) -> List[float]:
    """Scale metrics to 0-100 for radar comparison."""
    return [round((v / m) * 100, 1) if m > 0 else 0.0 for v, m in zip(values, max_vals)]


def render(
    matches_f: pd.DataFrame,
    wrangled_f: pd.DataFrame,
    active_filters: List[str],
    **_kwargs,
) -> None:
    """Render Player Search Profile & Head-to-Head Comparison."""
    render_page_header(
        title="Player Performance & Head-to-Head",
        description="Search any IPL player's career profile & season trajectory, or compare two players/teams side-by-side.",
        active_filters=active_filters,
    )

    if wrangled_f.empty:
        render_empty_state()
        return

    bat_stats = compute_batting_stats(wrangled_f)
    bowl_stats = compute_bowling_stats(wrangled_f)

    tab_profile, tab_h2h = st.tabs(["🔎 Player Profile & Trend", "⚔️ Head-to-Head Comparison"])

    with tab_profile:
        all_players = sorted(
            set(bat_stats["batter"].tolist()) | set(bowl_stats["bowler"].tolist())
        )
        if not all_players:
            render_empty_state("No players found in the filtered selection.")
            return

        default_idx = all_players.index("V Kohli") if "V Kohli" in all_players else 0
        selected_player = st.selectbox(
            "Search & Select Player",
            options=all_players,
            index=default_idx,
            help="Type a player's name to view combined batting & bowling metrics and season trends.",
        )

        p_bat = bat_stats[bat_stats["batter"] == selected_player]
        p_bowl = bowl_stats[bowl_stats["bowler"] == selected_player]

        runs = int(p_bat["runs"].iloc[0]) if not p_bat.empty else 0
        avg = p_bat["average"].iloc[0] if not p_bat.empty else np.nan
        sr = float(p_bat["strike_rate"].iloc[0]) if not p_bat.empty else 0.0
        fours = int(p_bat["fours"].iloc[0]) if not p_bat.empty else 0
        sixes = int(p_bat["sixes"].iloc[0]) if not p_bat.empty else 0
        wickets = int(p_bowl["wickets"].iloc[0]) if not p_bowl.empty else 0
        econ = float(p_bowl["economy"].iloc[0]) if not p_bowl.empty else 0.0

        render_kpi_row(
            [
                {"icon": "🏏", "label": "Runs", "value": f"{runs:,}", "caption": f"HS: {int(p_bat['highest_score'].iloc[0]) if not p_bat.empty else 0}", "help": "Total regular-innings runs."},
                {"icon": "📈", "label": "Batting Avg", "value": f"{avg:.2f}" if pd.notna(avg) else "N/A", "caption": f"SR: {sr:.1f}", "help": "Runs divided by dismissals."},
                {"icon": "💥", "label": "4s / 6s", "value": f"{fours} / {sixes}", "caption": "Boundaries", "help": "Total fours and sixes hit."},
                {"icon": "🎯", "label": "Wickets", "value": f"{wickets}", "caption": "Bowler wickets", "help": "Excludes run-outs & retired hurt."},
                {"icon": "⏱️", "label": "Economy", "value": f"{econ:.2f}" if wickets or not p_bowl.empty else "N/A", "caption": f"Overs: {p_bowl['overs'].iloc[0] if not p_bowl.empty else 0}", "help": "Bowler runs conceded per over."},
            ]
        )

        reg = wrangled_f[wrangled_f["is_super_over"] == 0]
        p_season_bat = (
            reg[reg["batter"] == selected_player]
            .groupby("season_year", as_index=False)
            .agg(runs=("batsman_runs", "sum"), balls=("is_batter_ball", "sum"))
        )
        p_season_bowl = (
            reg[reg["bowler"] == selected_player]
            .groupby("season_year", as_index=False)
            .agg(wickets=("is_bowler_wicket", "sum"))
        )

        if not p_season_bat.empty or not p_season_bowl.empty:
            fig_trend = go.Figure()
            if not p_season_bat.empty:
                fig_trend.add_trace(
                    go.Scatter(
                        x=p_season_bat["season_year"],
                        y=p_season_bat["runs"],
                        mode="lines+markers",
                        name="Runs Scored",
                        line={"color": COLORBLIND_PALETTE[0], "width": 3},
                    )
                )
            if not p_season_bowl.empty and p_season_bowl["wickets"].sum() > 0:
                fig_trend.add_trace(
                    go.Bar(
                        x=p_season_bowl["season_year"],
                        y=p_season_bowl["wickets"],
                        name="Wickets Taken",
                        marker_color=COLORBLIND_PALETTE[1],
                        opacity=0.65,
                        yaxis="y2",
                    )
                )
                fig_trend.update_layout(
                    yaxis2={"title": "Wickets", "overlaying": "y", "side": "right", "showgrid": False}
                )
            apply_ipl_plotly_theme(
                fig_trend,
                title=f"{selected_player} — Season-Wise Performance Trajectory",
                xaxis_title="Season (Year)",
                yaxis_title="Runs Scored",
            )
            best_yr_msg = (
                f"{selected_player}'s peak batting season in this view was "
                f"{int(p_season_bat.loc[p_season_bat['runs'].idxmax(), 'season_year'])} "
                f"with {int(p_season_bat['runs'].max()):,} runs."
                if not p_season_bat.empty
                else f"{selected_player} took {int(p_season_bowl['wickets'].sum())} wickets across {len(p_season_bowl)} seasons."
            )
            render_chart_with_insight(fig_trend, best_yr_msg, key="pp_trend")

    with tab_h2h:
        mode = st.radio(
            "Comparison Mode",
            options=["Compare 2 Batters", "Compare 2 Teams"],
            horizontal=True,
            help="Choose whether to compare two players or two IPL franchises.",
        )

        if mode == "Compare 2 Batters":
            batters = bat_stats["batter"].tolist()
            if len(batters) < 2:
                render_empty_state("At least 2 batters are needed for comparison.")
                return
            c1, c2 = st.columns(2)
            p1 = c1.selectbox("Player A", batters, index=0, key="h2h_p1")
            p2 = c2.selectbox("Player B", batters, index=min(1, len(batters) - 1), key="h2h_p2")

            r1 = bat_stats[bat_stats["batter"] == p1].iloc[0]
            r2 = bat_stats[bat_stats["batter"] == p2].iloc[0]

            comp_df = pd.DataFrame(
                {
                    "Metric": ["Runs", "Balls", "Average", "Strike Rate", "Fours", "Sixes", "Boundary %"],
                    p1: [r1["runs"], r1["balls"], r1["average"], r1["strike_rate"], r1["fours"], r1["sixes"], r1["boundary_pct"]],
                    p2: [r2["runs"], r2["balls"], r2["average"], r2["strike_rate"], r2["fours"], r2["sixes"], r2["boundary_pct"]],
                }
            )
            st.dataframe(comp_df, use_container_width=True, hide_index=True)

            cats = ["Runs", "Average", "Strike Rate", "Sixes", "Boundary %"]
            vals1 = [float(r1["runs"]), float(r1["average"] or 0), float(r1["strike_rate"]), float(r1["sixes"]), float(r1["boundary_pct"])]
            vals2 = [float(r2["runs"]), float(r2["average"] or 0), float(r2["strike_rate"]), float(r2["sixes"]), float(r2["boundary_pct"])]
            maxs = [max(a, b, 1.0) for a, b in zip(vals1, vals2)]

            fig_rad = go.Figure()
            fig_rad.add_trace(go.Scatterpolar(r=_normalize_radar(vals1, maxs), theta=cats, fill="toself", name=p1, line_color=COLORBLIND_PALETTE[0]))
            fig_rad.add_trace(go.Scatterpolar(r=_normalize_radar(vals2, maxs), theta=cats, fill="toself", name=p2, line_color=COLORBLIND_PALETTE[1]))
            fig_rad.update_layout(polar={"radialaxis": {"visible": True, "range": [0, 105]}})
            apply_ipl_plotly_theme(fig_rad, title=f"Normalized Radar Comparison: {p1} vs {p2}")
            lead = p1 if r1["runs"] >= r2["runs"] else p2
            render_chart_with_insight(
                fig_rad,
                f"{lead} leads on career volume ({max(int(r1['runs']), int(r2['runs'])):,} runs), while strike rates compare at {r1['strike_rate']:.1f} vs {r2['strike_rate']:.1f}.",
                key="h2h_radar_bat",
            )
        else:
            team_stats = compute_team_stats(matches_f)
            teams = team_stats["team"].tolist()
            if len(teams) < 2:
                render_empty_state("At least 2 teams are needed for comparison.")
                return
            c1, c2 = st.columns(2)
            t1 = c1.selectbox("Team A", teams, index=0, key="h2h_t1")
            t2 = c2.selectbox("Team B", teams, index=min(1, len(teams) - 1), key="h2h_t2")

            h2h_matches = matches_f[
                (~matches_f["is_no_result"])
                & (((matches_f["team1"] == t1) & (matches_f["team2"] == t2)) | ((matches_f["team1"] == t2) & (matches_f["team2"] == t1)))
            ]
            t1_h2h = int((h2h_matches["winner"] == t1).sum())
            t2_h2h = int((h2h_matches["winner"] == t2).sum())

            r1 = team_stats[team_stats["team"] == t1].iloc[0]
            r2 = team_stats[team_stats["team"] == t2].iloc[0]

            comp_df = pd.DataFrame(
                {
                    "Metric": ["Head-to-Head Wins", "Overall Matches", "Overall Wins", "Win %", "IPL Titles"],
                    t1: [t1_h2h, int(r1["matches_played"]), int(r1["wins"]), f"{r1['win_pct']:.1f}%", int(r1["titles"])],
                    t2: [t2_h2h, int(r2["matches_played"]), int(r2["wins"]), f"{r2['win_pct']:.1f}%", int(r2["titles"])],
                }
            )
            st.dataframe(comp_df, use_container_width=True, hide_index=True)

            cats = ["H2H Wins", "Overall Wins", "Win %", "Titles"]
            vals1 = [float(t1_h2h), float(r1["wins"]), float(r1["win_pct"]), float(r1["titles"])]
            vals2 = [float(t2_h2h), float(r2["wins"]), float(r2["win_pct"]), float(r2["titles"])]
            maxs = [max(a, b, 1.0) for a, b in zip(vals1, vals2)]

            fig_rad = go.Figure()
            fig_rad.add_trace(go.Scatterpolar(r=_normalize_radar(vals1, maxs), theta=cats, fill="toself", name=t1, line_color=get_team_color(t1, 0)))
            fig_rad.add_trace(go.Scatterpolar(r=_normalize_radar(vals2, maxs), theta=cats, fill="toself", name=t2, line_color=get_team_color(t2, 1)))
            fig_rad.update_layout(polar={"radialaxis": {"visible": True, "range": [0, 105]}})
            apply_ipl_plotly_theme(fig_rad, title=f"Franchise Radar: {t1} vs {t2}")
            render_chart_with_insight(
                fig_rad,
                f"In {len(h2h_matches)} head-to-head meetings, {t1} won {t1_h2h} and {t2} won {t2_h2h}.",
                key="h2h_radar_team",
            )
