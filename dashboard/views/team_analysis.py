"""Team Analysis page: franchise wins, titles, toss impact, and home/away splits."""

from __future__ import annotations

from typing import List

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from dashboard.components import (
    render_chart_with_insight,
    render_empty_state,
    render_page_header,
    render_styled_table,
)
from dashboard.theme import apply_ipl_plotly_theme, get_team_color
from src.config import COLORBLIND_PALETTE
from src.data_mining import (
    compute_home_away_stats,
    compute_season_winners,
    compute_team_stats,
    compute_toss_analysis,
)


def render(
    matches_f: pd.DataFrame,
    active_filters: List[str],
    **_kwargs,
) -> None:
    """Render Team Analysis tabs."""
    render_page_header(
        title="Team Analysis",
        description="Franchise win percentages, IPL titles, toss-decision impact, and primary home-city performance.",
        active_filters=active_filters,
    )

    if matches_f.empty:
        render_empty_state()
        return

    team_df = compute_team_stats(matches_f)
    if team_df.empty:
        render_empty_state("No decided matches in the selected filters.")
        return

    tab_standings, tab_toss, tab_home = st.tabs(
        ["🏆 Franchise Standings & Titles", "🪙 Toss Impact", "🏠 Home vs Away"]
    )

    with tab_standings:
        sorted_df = team_df.sort_values("win_pct", ascending=True)
        colors = [get_team_color(t, i) for i, t in enumerate(sorted_df["team"])]
        fig = go.Figure(
            go.Bar(
                x=sorted_df["win_pct"],
                y=sorted_df["team"],
                orientation="h",
                marker_color=colors,
                text=sorted_df["win_pct"].apply(lambda v: f"{v:.1f}%"),
                textposition="outside",
                hovertemplate="<b>%{y}</b><br>Win %: %{x:.2f}%<extra></extra>",
            )
        )
        apply_ipl_plotly_theme(fig, "Franchise Win Percentage", "Win %", "Team", show_legend=False)
        top_pct = team_df.sort_values("win_pct", ascending=False).iloc[0]
        render_chart_with_insight(
            fig,
            f"{top_pct['team']} holds the highest win percentage ({top_pct['win_pct']:.1f}%) across {int(top_pct['matches_played'])} decided matches.",
            key="team_win_pct_bar",
        )

        team_col_cfg = {
            "win_pct": st.column_config.ProgressColumn(
                "Win %",
                help="Percentage of decided matches won",
                format="%.1f%%",
                min_value=0,
                max_value=100,
            ),
            "titles": st.column_config.NumberColumn("IPL Titles", format="%d"),
        }
        render_styled_table(team_df, team_col_cfg, "team_standings.csv", "team_tbl")

        with st.expander("📅 Season-Wise Champions"):
            render_styled_table(
                compute_season_winners(matches_f),
                download_filename="season_champions.csv",
                key_prefix="team_champs",
            )

    with tab_toss:
        toss_res = compute_toss_analysis(matches_f)
        dec_df = toss_res["decision_counts"]
        if not dec_df.empty:
            fig_t = px.bar(
                dec_df,
                x="toss_decision",
                y="toss_win_pct",
                text=dec_df["toss_win_pct"].apply(lambda v: f"{v:.1f}%"),
                color="toss_decision",
                color_discrete_sequence=[COLORBLIND_PALETTE[0], COLORBLIND_PALETTE[1]],
            )
            apply_ipl_plotly_theme(fig_t, "Match Win % by Toss Decision", "Toss Decision", "Toss Winner Win %", show_legend=False)
            best_dec = dec_df.loc[dec_df["toss_win_pct"].idxmax()]
            render_chart_with_insight(
                fig_t,
                f"Teams choosing '{best_dec['toss_decision']}' after winning the toss won {best_dec['toss_win_pct']:.1f}% of the time (overall toss win rate: {toss_res['overall_toss_win_pct']:.1f}%).",
                key="team_toss_bar",
            )
            render_styled_table(dec_df, download_filename="toss_analysis.csv", key_prefix="toss_tbl")

    with tab_home:
        ha_df = compute_home_away_stats(matches_f)
        if ha_df.empty:
            render_empty_state("Home vs Away data unavailable for current selection.")
        else:
            fig_ha = px.bar(
                ha_df,
                x="team",
                y="win_pct",
                color="location_type",
                barmode="group",
                color_discrete_sequence=[COLORBLIND_PALETTE[2], COLORBLIND_PALETTE[4]],
            )
            apply_ipl_plotly_theme(fig_ha, "Home vs Away/Neutral Win % (Primary Home City Mapping)", "Franchise", "Win %")
            home_avg = ha_df[ha_df["location_type"] == "Home"]["win_pct"].mean()
            away_avg = ha_df[ha_df["location_type"] == "Away/Neutral"]["win_pct"].mean()
            render_chart_with_insight(
                fig_ha,
                f"Across franchises, average Home win rate is {home_avg:.1f}% vs {away_avg:.1f}% Away/Neutral (based on primary franchise home cities).",
                key="team_ha_bar",
            )
            render_styled_table(ha_df, download_filename="home_away_stats.csv", key_prefix="ha_tbl")
