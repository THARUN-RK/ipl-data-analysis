"""Data mining & cricket domain analytics (Batting, Bowling, Teams, Matches) and ML models."""

from __future__ import annotations

import logging
from typing import Any, Dict, Optional, Tuple

import numpy as np
import pandas as pd

from src.config import (
    DEFAULT_MIN_BALLS_BATTING,
    DEFAULT_MIN_OVERS_BOWLING,
    DEFAULT_MIN_RUNS_BATTING,
)

logger = logging.getLogger(__name__)

# Justified mapping of primary IPL franchise home cities (used only for Home vs Away analysis)
HOME_CITY_TEAM_MAP: Dict[str, Tuple[str, ...]] = {
    "Chennai": ("Chennai Super Kings",),
    "Mumbai": ("Mumbai Indians",),
    "Kolkata": ("Kolkata Knight Riders",),
    "Bengaluru": ("Royal Challengers Bengaluru",),
    "Bangalore": ("Royal Challengers Bengaluru",),
    "Hyderabad": ("Sunrisers Hyderabad", "Deccan Chargers"),
    "Jaipur": ("Rajasthan Royals",),
    "Delhi": ("Delhi Capitals",),
    "Chandigarh": ("Punjab Kings",),
    "Mohali": ("Punjab Kings",),
    "Ahmedabad": ("Gujarat Titans",),
    "Lucknow": ("Lucknow Super Giants",),
}


# ---------------------------------------------------------------------------
# A. Batting Analytics
# ---------------------------------------------------------------------------
def compute_batting_stats(wrangled_df: pd.DataFrame) -> pd.DataFrame:
    """Compute career batting statistics following official cricket rules.

    Rules enforced:
    - Excludes Super Over deliveries (is_super_over == 0).
    - Batting average = runs / dismissals (not innings).
    - Strike rate = (runs / legal_balls_faced) * 100 (wides excluded).
    - Byes & leg-byes excluded from batsman_runs.
    """
    reg = wrangled_df[wrangled_df["is_super_over"] == 0]
    if reg.empty:
        return pd.DataFrame()

    # Aggregate runs, balls faced, boundaries, and innings per batter
    batter_agg = (
        reg.groupby("batter", as_index=False)
        .agg(
            matches=("match_id", "nunique"),
            innings=("match_id", lambda s: reg.loc[s.index, ["match_id", "inning"]].drop_duplicates().shape[0]),
            runs=("batsman_runs", "sum"),
            balls=("is_batter_ball", "sum"),
            fours=("is_four", "sum"),
            sixes=("is_six", "sum"),
            boundaries=("is_boundary", "sum"),
        )
    )

    # Compute true dismissals from player_dismissed (handles non-striker run-outs)
    dismissals_df = (
        reg[reg["player_dismissed"] != "none"]
        .groupby("player_dismissed", as_index=False)
        .size()
        .rename(columns={"player_dismissed": "batter", "size": "dismissals"})
    )

    # Highest single-innings score per batter
    innings_scores = (
        reg.groupby(["batter", "match_id", "inning"], as_index=False)["batsman_runs"]
        .sum()
        .groupby("batter", as_index=False)["batsman_runs"]
        .max()
        .rename(columns={"batsman_runs": "highest_score"})
    )

    stats = batter_agg.merge(dismissals_df, on="batter", how="left").merge(
        innings_scores, on="batter", how="left"
    )
    stats["dismissals"] = stats["dismissals"].fillna(0).astype(int)
    stats["highest_score"] = stats["highest_score"].fillna(0).astype(int)
    stats["not_outs"] = (stats["innings"] - stats["dismissals"]).clip(lower=0)

    stats["average"] = np.where(
        stats["dismissals"] > 0,
        np.round(stats["runs"] / stats["dismissals"], 2),
        np.nan,
    )
    stats["strike_rate"] = np.where(
        stats["balls"] > 0,
        np.round((stats["runs"] / stats["balls"]) * 100.0, 2),
        0.0,
    )
    stats["boundary_runs"] = stats["fours"] * 4 + stats["sixes"] * 6
    stats["boundary_pct"] = np.where(
        stats["runs"] > 0,
        np.round((stats["boundary_runs"] / stats["runs"]) * 100.0, 2),
        0.0,
    )

    return stats.sort_values("runs", ascending=False).reset_index(drop=True)


def get_top_batting_tables(
    wrangled_df: pd.DataFrame,
    min_runs: int = DEFAULT_MIN_RUNS_BATTING,
    min_balls: int = DEFAULT_MIN_BALLS_BATTING,
    top_n: int = 10,
) -> Dict[str, pd.DataFrame]:
    """Return top-N leaderboards for runs, highest scores, averages, SR, 4s, and 6s."""
    stats = compute_batting_stats(wrangled_df)
    if stats.empty:
        return {k: pd.DataFrame() for k in ["top_scorers", "highest_scores", "best_averages", "highest_sr", "most_fours", "most_sixes"]}

    reg = wrangled_df[wrangled_df["is_super_over"] == 0]
    highest_scores = (
        reg.groupby(["batter", "batting_team", "bowling_team", "season_year", "match_id", "inning"], as_index=False)
        .agg(runs=("batsman_runs", "sum"), balls=("is_batter_ball", "sum"))
        .sort_values(["runs", "balls"], ascending=[False, True])
        .head(top_n)
        .reset_index(drop=True)
    )
    highest_scores["strike_rate"] = np.where(
        highest_scores["balls"] > 0,
        np.round((highest_scores["runs"] / highest_scores["balls"]) * 100, 2),
        0.0,
    )

    qualified_avg = stats[(stats["runs"] >= min_runs) & (stats["dismissals"] > 0)]
    qualified_sr = stats[stats["balls"] >= min_balls]

    return {
        "top_scorers": stats.head(top_n).reset_index(drop=True),
        "highest_scores": highest_scores,
        "best_averages": qualified_avg.sort_values("average", ascending=False).head(top_n).reset_index(drop=True),
        "highest_sr": qualified_sr.sort_values("strike_rate", ascending=False).head(top_n).reset_index(drop=True),
        "most_fours": stats.sort_values("fours", ascending=False).head(top_n).reset_index(drop=True),
        "most_sixes": stats.sort_values("sixes", ascending=False).head(top_n).reset_index(drop=True),
    }


# ---------------------------------------------------------------------------
# B. Bowling Analytics
# ---------------------------------------------------------------------------
def compute_bowling_stats(wrangled_df: pd.DataFrame) -> pd.DataFrame:
    """Compute career bowling statistics following official cricket rules.

    Rules enforced:
    - Excludes Super Over deliveries (is_super_over == 0).
    - Bowler wickets exclude run-out, retired hurt, retired out, obstructing field.
    - Economy = bowler_runs (excludes byes/leg-byes) / overs_bowled.
    """
    reg = wrangled_df[wrangled_df["is_super_over"] == 0]
    if reg.empty:
        return pd.DataFrame()

    bowler_agg = (
        reg.groupby("bowler", as_index=False)
        .agg(
            matches=("match_id", "nunique"),
            legal_balls=("is_legal_delivery", "sum"),
            runs_conceded=("bowler_runs", "sum"),
            wickets=("is_bowler_wicket", "sum"),
            dots=("is_dot_ball", "sum"),
        )
    )

    bowler_agg["overs"] = np.round(bowler_agg["legal_balls"] / 6.0, 1)
    bowler_agg["economy"] = np.where(
        bowler_agg["legal_balls"] > 0,
        np.round(bowler_agg["runs_conceded"] / (bowler_agg["legal_balls"] / 6.0), 2),
        0.0,
    )
    bowler_agg["average"] = np.where(
        bowler_agg["wickets"] > 0,
        np.round(bowler_agg["runs_conceded"] / bowler_agg["wickets"], 2),
        np.nan,
    )
    bowler_agg["strike_rate"] = np.where(
        bowler_agg["wickets"] > 0,
        np.round(bowler_agg["legal_balls"] / bowler_agg["wickets"], 2),
        np.nan,
    )

    # Best bowling figures per bowler: most wickets, then fewest runs in a single match
    match_spells = (
        reg.groupby(["bowler", "match_id", "inning"], as_index=False)
        .agg(wickets=("is_bowler_wicket", "sum"), runs=("bowler_runs", "sum"))
        .sort_values(["wickets", "runs"], ascending=[False, True])
    )
    best_per_bowler = match_spells.drop_duplicates(subset=["bowler"], keep="first").copy()
    best_per_bowler["best_figures"] = (
        best_per_bowler["wickets"].astype(int).astype(str)
        + "/"
        + best_per_bowler["runs"].astype(int).astype(str)
    )

    stats = bowler_agg.merge(
        best_per_bowler[["bowler", "best_figures"]], on="bowler", how="left"
    )
    return stats.sort_values(["wickets", "economy"], ascending=[False, True]).reset_index(drop=True)


def get_top_bowling_tables(
    wrangled_df: pd.DataFrame,
    min_overs: int = DEFAULT_MIN_OVERS_BOWLING,
    top_n: int = 10,
) -> Dict[str, pd.DataFrame]:
    """Return top-N bowling leaderboards: wickets, economy, and single-match figures."""
    stats = compute_bowling_stats(wrangled_df)
    if stats.empty:
        return {k: pd.DataFrame() for k in ["most_wickets", "best_economy", "best_figures"]}

    reg = wrangled_df[wrangled_df["is_super_over"] == 0]
    best_figures = (
        reg.groupby(["bowler", "bowling_team", "batting_team", "season_year", "match_id", "inning"], as_index=False)
        .agg(
            wickets=("is_bowler_wicket", "sum"),
            runs_conceded=("bowler_runs", "sum"),
            legal_balls=("is_legal_delivery", "sum"),
        )
        .sort_values(["wickets", "runs_conceded"], ascending=[False, True])
        .head(top_n)
        .reset_index(drop=True)
    )
    best_figures["figures"] = (
        best_figures["wickets"].astype(int).astype(str)
        + "/"
        + best_figures["runs_conceded"].astype(int).astype(str)
    )

    qualified_econ = stats[stats["overs"] >= min_overs]

    return {
        "most_wickets": stats.head(top_n).reset_index(drop=True),
        "best_economy": qualified_econ.sort_values("economy", ascending=True).head(top_n).reset_index(drop=True),
        "best_figures": best_figures,
    }


# ---------------------------------------------------------------------------
# C. Team Analytics
# ---------------------------------------------------------------------------
def compute_season_winners(matches_df: pd.DataFrame) -> pd.DataFrame:
    """Identify the IPL champion for each season."""
    valid = matches_df[~matches_df["is_no_result"]].sort_values(["season_year", "date", "match_id"])
    if valid.empty:
        return pd.DataFrame(columns=["season_year", "champion", "runner_up", "venue", "date"])

    if "match_type" in valid.columns and valid["match_type"].str.lower().eq("final").any():
        finals = valid[valid["match_type"].str.lower() == "final"].drop_duplicates("season_year", keep="last")
    else:
        finals = valid.groupby("season_year", as_index=False).last()

    finals = finals.copy()
    finals["runner_up"] = np.where(
        finals["winner"] == finals["team1"], finals["team2"], finals["team1"]
    )
    return (
        finals[["season_year", "winner", "runner_up", "venue", "date"]]
        .rename(columns={"winner": "champion"})
        .sort_values("season_year")
        .reset_index(drop=True)
    )


def compute_team_stats(matches_df: pd.DataFrame) -> pd.DataFrame:
    """Compute matches played, wins, losses, win %, and IPL titles per team."""
    decided = matches_df[~matches_df["is_no_result"]].copy()
    if decided.empty:
        return pd.DataFrame()

    t1 = decided[["team1", "winner"]].rename(columns={"team1": "team"})
    t2 = decided[["team2", "winner"]].rename(columns={"team2": "team"})
    all_appearances = pd.concat([t1, t2], ignore_index=True)

    team_df = (
        all_appearances.groupby("team", as_index=False)
        .agg(
            matches_played=("winner", "count"),
            wins=("winner", lambda s: int((s == all_appearances.loc[s.index, "team"]).sum())),
        )
    )
    team_df["losses"] = team_df["matches_played"] - team_df["wins"]
    team_df["win_pct"] = np.round((team_df["wins"] / team_df["matches_played"]) * 100.0, 2)

    titles = compute_season_winners(matches_df)
    title_counts = titles["champion"].value_counts().rename_axis("team").reset_index(name="titles")

    team_df = team_df.merge(title_counts, on="team", how="left")
    team_df["titles"] = team_df["titles"].fillna(0).astype(int)
    return team_df.sort_values(["wins", "win_pct"], ascending=[False, False]).reset_index(drop=True)


def compute_toss_analysis(matches_df: pd.DataFrame) -> Dict[str, Any]:
    """Analyze toss decisions (bat vs field) and toss-winner match win rates."""
    decided = matches_df[~matches_df["is_no_result"]].copy()
    if decided.empty:
        return {"decision_counts": pd.DataFrame(), "overall_toss_win_pct": 0.0}

    decided["toss_decision"] = decided["toss_decision"].astype(str).str.strip().str.lower()
    summary = (
        decided.groupby("toss_decision", as_index=False)
        .agg(
            matches=("match_id", "count"),
            toss_winner_wins=("toss_winner_won_match", "sum"),
        )
    )
    summary["toss_win_pct"] = np.round((summary["toss_winner_wins"] / summary["matches"]) * 100.0, 2)

    overall_pct = round(float(decided["toss_winner_won_match"].mean() * 100.0), 2)
    return {
        "decision_counts": summary,
        "overall_toss_win_pct": overall_pct,
    }


def compute_home_away_stats(matches_df: pd.DataFrame) -> pd.DataFrame:
    """Compute Home vs Away win rates using the justified HOME_CITY_TEAM_MAP."""
    decided = matches_df[~matches_df["is_no_result"]].copy()
    if decided.empty or "city" not in decided.columns:
        return pd.DataFrame()

    rows = []
    for _, row in decided.iterrows():
        home_teams = HOME_CITY_TEAM_MAP.get(str(row["city"]).strip(), ())
        for team_col in ("team1", "team2"):
            team = row[team_col]
            location_type = "Home" if team in home_teams else "Away/Neutral"
            rows.append(
                {
                    "team": team,
                    "location_type": location_type,
                    "won": int(row["winner"] == team),
                }
            )

    ha_df = pd.DataFrame(rows)
    return (
        ha_df.groupby(["team", "location_type"], as_index=False)
        .agg(matches=("won", "count"), wins=("won", "sum"))
        .assign(win_pct=lambda d: np.round((d["wins"] / d["matches"]) * 100.0, 2))
        .sort_values(["team", "location_type"])
        .reset_index(drop=True)
    )


# ---------------------------------------------------------------------------
# D. Match & Venue Analytics
# ---------------------------------------------------------------------------
def compute_match_stats(
    matches_df: pd.DataFrame,
    wrangled_df: pd.DataFrame,
) -> Dict[str, pd.DataFrame]:
    """Compute highest-scoring matches, venue stats, season trends, and winning margins."""
    reg = wrangled_df[wrangled_df["is_super_over"] == 0]

    match_totals = (
        reg.groupby(["match_id", "season_year", "date", "team1", "team2", "venue", "winner"], as_index=False)
        .agg(total_match_runs=("total_runs", "sum"))
        .sort_values("total_match_runs", ascending=False)
    )

    # First-innings totals per match for venue average 1st-innings score
    first_inn = (
        reg[reg["inning"] == 1]
        .groupby(["match_id", "venue"], as_index=False)["total_runs"]
        .sum()
        .rename(columns={"total_runs": "first_innings_runs"})
    )

    venue_matches = matches_df[~matches_df["is_no_result"]].merge(
        first_inn[["match_id", "first_innings_runs"]], on="match_id", how="left"
    )
    venue_matches["chased_won"] = (
        ((venue_matches["toss_decision"] == "field") & venue_matches["toss_winner_won_match"])
        | ((venue_matches["toss_decision"] == "bat") & (~venue_matches["toss_winner_won_match"]))
    )

    venue_stats = (
        venue_matches.groupby("venue", as_index=False)
        .agg(
            matches=("match_id", "count"),
            avg_first_innings=("first_innings_runs", "mean"),
            chase_win_pct=("chased_won", lambda s: float(s.mean() * 100.0)),
        )
        .sort_values("matches", ascending=False)
        .reset_index(drop=True)
    )
    venue_stats["avg_first_innings"] = venue_stats["avg_first_innings"].round(1)
    venue_stats["chase_win_pct"] = venue_stats["chase_win_pct"].round(1)

    season_summary = (
        matches_df.groupby("season_year", as_index=False)
        .agg(matches=("match_id", "nunique"))
        .sort_values("season_year")
        .reset_index(drop=True)
    )
    season_runs = (
        reg.groupby("season_year", as_index=False)
        .agg(
            total_runs=("total_runs", "sum"),
            sixes=("is_six", "sum"),
            fours=("is_four", "sum"),
        )
    )
    season_summary = season_summary.merge(season_runs, on="season_year", how="left")

    return {
        "highest_scoring_matches": match_totals.head(15).reset_index(drop=True),
        "venue_stats": venue_stats,
        "season_summary": season_summary,
        "season_winners": compute_season_winners(matches_df),
    }
