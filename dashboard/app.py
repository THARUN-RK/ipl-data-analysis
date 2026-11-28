"""Main entry point for the IPL Data Analysis Streamlit Dashboard."""

from __future__ import annotations

import importlib
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple

import pandas as pd
import streamlit as st
from streamlit_option_menu import option_menu

# Ensure project root is on sys.path when invoked via `streamlit run dashboard/app.py`
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from dashboard.theme import inject_custom_css
from src.config import (
    DEFAULT_MIN_BALLS_BATTING,
    DEFAULT_MIN_OVERS_BOWLING,
    DEFAULT_MIN_RUNS_BATTING,
)
from src.data_cleaning import DatasetValidationError, run_cleaning_pipeline
from src.data_wrangling import wrangle_ipl_data

st.set_page_config(
    page_title="IPL Cricket Data Mining & Analytics",
    page_icon="🏏",
    layout="wide",
    initial_sidebar_state="expanded",
)


@st.cache_data(show_spinner=False)
def load_and_prepare_data() -> Tuple[pd.DataFrame, pd.DataFrame, Dict[str, Any]]:
    """Load, clean, and wrangle IPL datasets once and cache in memory."""
    matches_clean, deliveries_clean, quality_report = run_cleaning_pipeline(save_outputs=False)
    matches_enriched, wrangled = wrangle_ipl_data(matches_clean, deliveries_clean, save_output=False)
    return matches_enriched, wrangled, quality_report


PAGE_REGISTRY = [
    ("Overview", "house-fill", "dashboard.views.overview"),
    ("Player Performance", "person-badge-fill", "dashboard.views.player_performance"),
    ("Batting", "trophy-fill", "dashboard.views.batting"),
    ("Bowling", "bullseye", "dashboard.views.bowling"),
    ("Team Analysis", "shield-shaded", "dashboard.views.team_analysis"),
    ("Match Analysis", "calendar-event-fill", "dashboard.views.match_analysis"),
    ("Data Mining Results", "cpu-fill", "dashboard.views.data_mining_results"),
    ("Data Quality", "clipboard-check-fill", "dashboard.views.data_quality"),
    ("Dataset Preview", "table", "dashboard.views.dataset_preview"),
]


def main() -> None:
    """Render sidebar navigation, global filters, and active view."""
    inject_custom_css()

    try:
        with st.spinner("Loading and wrangling IPL dataset..."):
            matches_df, wrangled_df, quality_report = load_and_prepare_data()
    except DatasetValidationError as exc:
        st.error(
            f"**Dataset Not Ready**\n\n{exc}\n\n"
            "Fix: Download `matches.csv` and `deliveries.csv` from Kaggle and place them in `dataset/`.",
            icon="🚨",
        )
        st.stop()
    except Exception:
        st.error(
            "An unexpected error occurred while loading the dataset. "
            "Please verify your CSV files in `dataset/` and try again.",
            icon="🚨",
        )
        st.stop()

    min_season = int(matches_df["season_year"].min())
    max_season = int(matches_df["season_year"].max())
    all_teams = sorted(pd.unique(pd.concat([matches_df["team1"], matches_df["team2"]])).tolist())
    all_venues = sorted(matches_df["venue"].dropna().unique().tolist())

    # Initialize persistent session_state filters
    if "season_range" not in st.session_state:
        st.session_state["season_range"] = (min_season, max_season)
    if "selected_teams" not in st.session_state:
        st.session_state["selected_teams"] = []
    if "selected_venues" not in st.session_state:
        st.session_state["selected_venues"] = []
    if "min_runs" not in st.session_state:
        st.session_state["min_runs"] = DEFAULT_MIN_RUNS_BATTING
    if "min_balls" not in st.session_state:
        st.session_state["min_balls"] = DEFAULT_MIN_BALLS_BATTING
    if "min_overs" not in st.session_state:
        st.session_state["min_overs"] = DEFAULT_MIN_OVERS_BOWLING

    with st.sidebar:
        st.markdown("## 🏏 IPL Analytics")
        st.caption("Data Wrangling & Data Mining")

        page_titles = [p[0] for p in PAGE_REGISTRY]
        page_icons = [p[1] for p in PAGE_REGISTRY]
        selected_page = option_menu(
            menu_title=None,
            options=page_titles,
            icons=page_icons,
            default_index=0,
            styles={
                "container": {"padding": "0.2rem", "background-color": "transparent"},
                "nav-link": {"font-size": "0.9rem", "padding": "0.45rem 0.75rem"},
                "nav-link-selected": {"background-color": "#0B2545", "color": "#FFFFFF"},
            },
        )

        st.markdown("### Global Filters")
        season_range = st.slider(
            "Season Range",
            min_value=min_season,
            max_value=max_season,
            key="season_range",
            help="Filter all charts and tables to matches within these IPL seasons.",
        )
        selected_teams = st.multiselect(
            "Teams",
            options=all_teams,
            key="selected_teams",
            placeholder="All franchises",
            help="Filter matches involving any of the selected franchises.",
        )
        selected_venues = st.multiselect(
            "Venues",
            options=all_venues,
            key="selected_venues",
            placeholder="All stadiums",
            help="Filter matches played at specific standardized stadiums.",
        )

        with st.expander("⚙️ Metric Thresholds", expanded=False):
            min_runs = st.slider(
                "Min Runs (Batting Avg)",
                min_value=50,
                max_value=2000,
                step=50,
                key="min_runs",
                help="Minimum career runs required for Batting Average leaderboard.",
            )
            min_balls = st.slider(
                "Min Balls (Strike Rate)",
                min_value=50,
                max_value=1500,
                step=50,
                key="min_balls",
                help="Minimum legal balls faced for Strike Rate & K-Means clustering.",
            )
            min_overs = st.slider(
                "Min Overs (Economy)",
                min_value=5,
                max_value=150,
                step=5,
                key="min_overs",
                help="Minimum overs bowled for Economy leaderboard.",
            )

        if st.button("🔄 Reset Filters", use_container_width=True):
            st.session_state["season_range"] = (min_season, max_season)
            st.session_state["selected_teams"] = []
            st.session_state["selected_venues"] = []
            st.session_state["min_runs"] = DEFAULT_MIN_RUNS_BATTING
            st.session_state["min_balls"] = DEFAULT_MIN_BALLS_BATTING
            st.session_state["min_overs"] = DEFAULT_MIN_OVERS_BOWLING
            st.rerun()

    # Apply global filters to matches and wrangled deliveries
    m_mask = (matches_df["season_year"] >= season_range[0]) & (
        matches_df["season_year"] <= season_range[1]
    )
    if selected_teams:
        m_mask &= matches_df["team1"].isin(selected_teams) | matches_df["team2"].isin(selected_teams)
    if selected_venues:
        m_mask &= matches_df["venue"].isin(selected_venues)

    matches_f = matches_df[m_mask].copy()
    wrangled_f = wrangled_df[wrangled_df["match_id"].isin(matches_f["match_id"])].copy()

    active_filters = [f"Seasons: {season_range[0]}–{season_range[1]}"]
    if selected_teams:
        active_filters.append(f"Teams: {', '.join(selected_teams[:3])}{'...' if len(selected_teams) > 3 else ''}")
    if selected_venues:
        active_filters.append(f"Venues: {len(selected_venues)} selected")

    # Route to selected page module
    module_path = dict((p[0], p[2]) for p in PAGE_REGISTRY)[selected_page]
    try:
        view_mod = importlib.import_module(module_path)
        view_mod.render(
            matches_df=matches_df,
            wrangled_df=wrangled_df,
            matches_f=matches_f,
            wrangled_f=wrangled_f,
            quality_report=quality_report,
            active_filters=active_filters,
            min_runs=min_runs,
            min_balls=min_balls,
            min_overs=min_overs,
        )
    except ModuleNotFoundError:
        st.info(f"The '{selected_page}' page will be added in Phase 6C.")


if __name__ == "__main__":
    main()
