"""Data mining & cricket domain analytics (Batting, Bowling, Teams, Matches) and ML models."""

from __future__ import annotations

import logging
from typing import Any, Dict, Optional, Tuple

import numpy as np
import pandas as pd

from src.config import (
    APRIORI_MIN_CONFIDENCE,
    APRIORI_MIN_SUPPORT,
    DECISION_TREE_TEST_RATIO,
    DEFAULT_MIN_BALLS_BATTING,
    DEFAULT_MIN_BALLS_CLUSTERING,
    DEFAULT_MIN_OVERS_BOWLING,
    DEFAULT_MIN_RUNS_BATTING,
    KMEANS_K_RANGE,
    RANDOM_STATE,
)
from mlxtend.frequent_patterns import apriori, association_rules
from sklearn.cluster import KMeans
from sklearn.compose import ColumnTransformer
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    silhouette_score,
)
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.tree import DecisionTreeClassifier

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

    # Highest single-innings score, 50s, and 100s per batter
    inn_totals = (
        reg.groupby(["batter", "match_id", "inning"], as_index=False)["batsman_runs"]
        .sum()
    )
    innings_scores = (
        inn_totals.groupby("batter", as_index=False)
        .agg(
            highest_score=("batsman_runs", "max"),
            fifties=("batsman_runs", lambda s: int(((s >= 50) & (s < 100)).sum())),
            hundreds=("batsman_runs", lambda s: int((s >= 100).sum())),
        )
    )

    stats = batter_agg.merge(dismissals_df, on="batter", how="left").merge(
        innings_scores, on="batter", how="left"
    )
    stats["dismissals"] = stats["dismissals"].fillna(0).astype(int)
    stats["highest_score"] = stats["highest_score"].fillna(0).astype(int)
    stats["fifties"] = stats["fifties"].fillna(0).astype(int)
    stats["hundreds"] = stats["hundreds"].fillna(0).astype(int)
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
    bowler_agg["dot_ball_pct"] = np.where(
        bowler_agg["legal_balls"] > 0,
        np.round((bowler_agg["dots"] / bowler_agg["legal_balls"]) * 100.0, 2),
        0.0,
    )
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

    # First-innings and second-innings totals per match for venue stats
    first_inn = (
        reg[reg["inning"] == 1]
        .groupby(["match_id", "venue"], as_index=False)["total_runs"]
        .sum()
        .rename(columns={"total_runs": "first_innings_runs"})
    )
    second_inn = (
        reg[reg["inning"] == 2]
        .groupby(["match_id", "venue"], as_index=False)["total_runs"]
        .sum()
        .rename(columns={"total_runs": "second_innings_runs"})
    )

    venue_matches = (
        matches_df[~matches_df["is_no_result"]]
        .merge(first_inn[["match_id", "first_innings_runs"]], on="match_id", how="left")
        .merge(second_inn[["match_id", "second_innings_runs"]], on="match_id", how="left")
    )
    venue_matches["chased_won"] = (
        ((venue_matches["toss_decision"] == "field") & venue_matches["toss_winner_won_match"])
        | ((venue_matches["toss_decision"] == "bat") & (~venue_matches["toss_winner_won_match"]))
    )
    venue_matches["highest_inn_score"] = venue_matches[
        ["first_innings_runs", "second_innings_runs"]
    ].max(axis=1)

    venue_stats = (
        venue_matches.groupby("venue", as_index=False)
        .agg(
            matches=("match_id", "count"),
            avg_first_innings=("first_innings_runs", "mean"),
            avg_second_innings=("second_innings_runs", "mean"),
            highest_score=("highest_inn_score", "max"),
            chase_win_pct=("chased_won", lambda s: float(s.mean() * 100.0)),
        )
        .sort_values("matches", ascending=False)
        .reset_index(drop=True)
    )
    venue_stats["avg_first_innings"] = venue_stats["avg_first_innings"].round(1)
    venue_stats["avg_second_innings"] = venue_stats["avg_second_innings"].round(1)
    venue_stats["highest_score"] = venue_stats["highest_score"].fillna(0).astype(int)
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


# ---------------------------------------------------------------------------
# E. Data Mining Algorithms (K-Means, Decision Tree, Apriori)
# ---------------------------------------------------------------------------
def _label_clusters_plain_english(summary_df: pd.DataFrame) -> Dict[int, str]:
    """Generate data-driven plain-English archetypes from cluster centroids."""
    labels: Dict[int, str] = {}
    if summary_df.empty:
        return labels

    runs_med = summary_df["runs"].median()
    sr_med = summary_df["strike_rate"].median()
    avg_med = summary_df["average"].median()

    for _, row in summary_df.iterrows():
        cid = int(row["cluster"])
        high_runs = row["runs"] >= runs_med
        high_sr = row["strike_rate"] >= sr_med
        high_avg = row["average"] >= avg_med

        if high_runs and high_avg and high_sr:
            desc = "Elite All-Round Match Winners (High Volume, Avg & SR)"
        elif high_runs and high_avg:
            desc = "Consistent Run-Machine Anchors (High Volume & Avg)"
        elif high_sr and not high_avg:
            desc = "Explosive Power-Hitters / Finishers (High SR & Boundary %)"
        elif high_avg and not high_runs:
            desc = "Efficient Accumulators (Solid Avg, Moderate Volume)"
        elif high_sr:
            desc = "Aggressive Impact Batters (High Strike Rate)"
        else:
            desc = "Support / Lower-Volume Batters (Lower Runs & SR)"
        labels[cid] = desc
    return labels


def run_kmeans_player_clustering(
    wrangled_df: pd.DataFrame,
    min_balls: int = DEFAULT_MIN_BALLS_CLUSTERING,
    n_clusters: Optional[int] = None,
) -> Dict[str, Any]:
    """Segment batsmen using K-Means on standardized batting features.

    Features: runs, strike_rate, average, boundary_pct.
    Uses Elbow (inertia) and Silhouette score to evaluate K in KMEANS_K_RANGE.
    """
    stats = compute_batting_stats(wrangled_df)
    feature_cols = ["runs", "strike_rate", "average", "boundary_pct"]
    eligible = stats[(stats["balls"] >= min_balls) & stats["average"].notna()].copy()

    if len(eligible) < 6:
        return {
            "clustered_players": pd.DataFrame(),
            "elbow_df": pd.DataFrame(),
            "cluster_summary": pd.DataFrame(),
            "optimal_k": 0,
            "error": "Not enough players meet the minimum balls threshold for clustering.",
        }

    scaler = StandardScaler()
    x_scaled = scaler.fit_transform(eligible[feature_cols])

    k_min, k_max = KMEANS_K_RANGE
    k_max = min(k_max, len(eligible) - 1)
    k_rows = []
    for k in range(k_min, k_max + 1):
        km = KMeans(n_clusters=k, random_state=RANDOM_STATE, n_init=10)
        preds = km.fit_predict(x_scaled)
        sil = float(silhouette_score(x_scaled, preds))
        k_rows.append({"k": k, "inertia": round(float(km.inertia_), 2), "silhouette": round(sil, 4)})

    elbow_df = pd.DataFrame(k_rows)

    if n_clusters is None:
        # Prefer K >= 3 if available for richer segmentation, otherwise best silhouette
        candidates = elbow_df[elbow_df["k"] >= 3] if (elbow_df["k"] >= 3).any() else elbow_df
        optimal_k = int(candidates.loc[candidates["silhouette"].idxmax(), "k"])
    else:
        optimal_k = max(2, min(int(n_clusters), k_max))

    final_km = KMeans(n_clusters=optimal_k, random_state=RANDOM_STATE, n_init=10)
    eligible["cluster"] = final_km.fit_predict(x_scaled)

    cluster_summary = (
        eligible.groupby("cluster", as_index=False)
        .agg(
            player_count=("batter", "count"),
            runs=("runs", "mean"),
            strike_rate=("strike_rate", "mean"),
            average=("average", "mean"),
            boundary_pct=("boundary_pct", "mean"),
        )
        .round(2)
    )

    label_map = _label_clusters_plain_english(cluster_summary)
    cluster_summary["cluster_label"] = cluster_summary["cluster"].map(label_map)
    eligible["cluster_label"] = eligible["cluster"].map(label_map)

    return {
        "clustered_players": eligible.sort_values(["cluster", "runs"], ascending=[True, False]).reset_index(drop=True),
        "elbow_df": elbow_df,
        "cluster_summary": cluster_summary,
        "optimal_k": optimal_k,
        "error": None,
    }


def run_decision_tree_match_prediction(
    matches_df: pd.DataFrame,
    max_depth: int = 5,
    test_ratio: float = DECISION_TREE_TEST_RATIO,
) -> Dict[str, Any]:
    """Predict match winner using strictly pre-match features and chronological split.

    Pre-match features only: team1, team2, toss_winner, toss_decision, venue, season_year.
    No leakage: excludes result_margin, player_of_match, and in-match stats.
    """
    decided = matches_df[~matches_df["is_no_result"]].copy()
    decided = decided.sort_values(["date", "match_id"]).reset_index(drop=True)

    if len(decided) < 40:
        return {"error": "Not enough decided matches for chronological train/test split."}

    decided["team1_won"] = (decided["winner"] == decided["team1"]).astype(int)

    cat_features = ["team1", "team2", "toss_winner", "toss_decision", "venue"]
    num_features = ["season_year"]
    feature_cols = cat_features + num_features

    split_idx = int(len(decided) * (1.0 - test_ratio))
    train_df = decided.iloc[:split_idx]
    test_df = decided.iloc[split_idx:]

    x_train, y_train = train_df[feature_cols], train_df["team1_won"]
    x_test, y_test = test_df[feature_cols], test_df["team1_won"]

    preprocessor = ColumnTransformer(
        transformers=[
            ("cat", OneHotEncoder(handle_unknown="ignore"), cat_features),
            ("num", "passthrough", num_features),
        ]
    )

    clf = Pipeline(
        steps=[
            ("preprocessor", preprocessor),
            (
                "model",
                DecisionTreeClassifier(
                    max_depth=max_depth,
                    min_samples_leaf=10,
                    random_state=RANDOM_STATE,
                ),
            ),
        ]
    )
    clf.fit(x_train, y_train)
    y_pred = clf.predict(x_test)

    majority_class = int(y_train.mode().iloc[0])
    baseline_pred = np.full(len(y_test), majority_class)
    baseline_acc = float(accuracy_score(y_test, baseline_pred))

    ohe = clf.named_steps["preprocessor"].named_transformers_["cat"]
    encoded_names = list(ohe.get_feature_names_out(cat_features)) + num_features
    importances = clf.named_steps["model"].feature_importances_

    feat_imp_df = (
        pd.DataFrame({"feature": encoded_names, "importance": importances})
        .sort_values("importance", ascending=False)
        .head(15)
        .reset_index(drop=True)
    )

    acc = float(accuracy_score(y_test, y_pred))
    return {
        "accuracy": round(acc, 4),
        "baseline_accuracy": round(baseline_acc, 4),
        "precision": round(float(precision_score(y_test, y_pred, zero_division=0)), 4),
        "recall": round(float(recall_score(y_test, y_pred, zero_division=0)), 4),
        "f1": round(float(f1_score(y_test, y_pred, zero_division=0)), 4),
        "confusion_matrix": confusion_matrix(y_test, y_pred).tolist(),
        "feature_importance": feat_imp_df,
        "train_size": len(train_df),
        "test_size": len(test_df),
        "discussion": (
            f"Pre-match Decision Tree accuracy is {acc:.1%} vs majority-class baseline "
            f"{baseline_acc:.1%}. Modest accuracy is expected because pre-match metadata "
            "(teams, toss, venue, season) cannot capture live match execution, player form, "
            "or pitch deterioration without data leakage."
        ),
        "error": None,
    }


def run_apriori_association_rules(
    wrangled_df: pd.DataFrame,
    min_support: float = APRIORI_MIN_SUPPORT,
    min_confidence: float = APRIORI_MIN_CONFIDENCE,
) -> Dict[str, Any]:
    """Mine innings-level tactical association rules using Apriori (mlxtend)."""
    reg = wrangled_df[
        (wrangled_df["is_super_over"] == 0)
        & (wrangled_df["inning"].isin([1, 2]))
        & (~wrangled_df["is_no_result"])
    ].copy()

    if reg.empty:
        return {"rules": pd.DataFrame(), "top_rules": pd.DataFrame(), "error": "No innings data available."}

    # Aggregate each match innings into a single transaction row
    inn = (
        reg.groupby(["match_id", "inning"], as_index=False)
        .agg(
            total_runs=("total_runs", "sum"),
            boundaries=("is_boundary", "sum"),
            batting_team_won=("batting_team_won", "first"),
            batting_first=("batting_first", "first"),
            toss_won_by_bat=("toss_winner", lambda s: s.iloc[0] == reg.loc[s.index, "batting_team"].iloc[0]),
        )
    )

    pp = (
        reg[reg["match_phase"] == "Powerplay"]
        .groupby(["match_id", "inning"], as_index=False)
        .agg(pp_runs=("total_runs", "sum"), pp_wickets=("is_wicket", "sum"))
    )
    death = (
        reg[reg["match_phase"] == "Death"]
        .groupby(["match_id", "inning"], as_index=False)
        .agg(death_runs=("total_runs", "sum"))
    )

    inn = inn.merge(pp, on=["match_id", "inning"], how="left").merge(
        death, on=["match_id", "inning"], how="left"
    )
    inn[["pp_runs", "pp_wickets", "death_runs"]] = inn[["pp_runs", "pp_wickets", "death_runs"]].fillna(0)

    pp_med = inn["pp_runs"].median()
    death_med = inn["death_runs"].median()
    bnd_med = inn["boundaries"].median()

    basket = pd.DataFrame(
        {
            "Powerplay_Runs_High": inn["pp_runs"] >= pp_med,
            "Powerplay_Runs_Low": inn["pp_runs"] < pp_med,
            "Early_Wickets": inn["pp_wickets"] >= 2,
            "Death_Runs_High": inn["death_runs"] >= death_med,
            "High_Boundaries": inn["boundaries"] >= bnd_med,
            "Batting_First": inn["batting_first"],
            "Chasing": ~inn["batting_first"],
            "Toss_Won_By_Batting_Team": inn["toss_won_by_bat"],
            "Won": inn["batting_team_won"],
            "Lost": ~inn["batting_team_won"],
        }
    ).astype(bool)

    freq = apriori(basket, min_support=min_support, use_colnames=True)
    if freq.empty:
        return {"rules": pd.DataFrame(), "top_rules": pd.DataFrame(), "error": "No frequent itemsets found at this support."}

    rules = association_rules(freq, metric="confidence", min_threshold=min_confidence)
    if rules.empty:
        return {"rules": pd.DataFrame(), "top_rules": pd.DataFrame(), "error": "No rules met the confidence threshold."}

    rules = rules.copy()
    rules["antecedents"] = rules["antecedents"].apply(lambda s: ", ".join(sorted(list(s))))
    rules["consequents"] = rules["consequents"].apply(lambda s: ", ".join(sorted(list(s))))
    rules = rules[["antecedents", "consequents", "support", "confidence", "lift"]].sort_values(
        ["lift", "confidence"], ascending=[False, False]
    ).reset_index(drop=True)
    rules[["support", "confidence", "lift"]] = rules[["support", "confidence", "lift"]].round(4)

    # Highlight up to 3 interesting rules (preferring outcome-linked rules)
    outcome_rules = rules[rules["consequents"].isin(["Won", "Lost"])]
    top_rules = (outcome_rules if len(outcome_rules) >= 3 else rules).head(3).reset_index(drop=True)

    return {
        "rules": rules,
        "top_rules": top_rules,
        "transactions_count": len(basket),
        "error": None,
    }


def compute_extra_analytics(
    matches_df: pd.DataFrame,
    wrangled_df: pd.DataFrame,
) -> Dict[str, Any]:
    """Compute Orange/Purple Caps, runs-by-over, wicket types, correlations, and team-season matrix."""
    reg = wrangled_df[wrangled_df["is_super_over"] == 0]

    orange_cap = (
        reg.groupby(["season_year", "batter"], as_index=False)["batsman_runs"]
        .sum()
        .sort_values(["season_year", "batsman_runs"], ascending=[False, False])
        .drop_duplicates("season_year")
        .rename(columns={"batsman_runs": "runs"})
        .sort_values("season_year", ascending=False)
        .reset_index(drop=True)
    )

    purple_cap = (
        reg.groupby(["season_year", "bowler"], as_index=False)["is_bowler_wicket"]
        .sum()
        .sort_values(["season_year", "is_bowler_wicket"], ascending=[False, False])
        .drop_duplicates("season_year")
        .rename(columns={"is_bowler_wicket": "wickets"})
        .sort_values("season_year", ascending=False)
        .reset_index(drop=True)
    )

    runs_by_over = (
        reg.groupby("over", as_index=False)
        .agg(total_runs=("total_runs", "sum"), avg_runs=("total_runs", "mean"), wickets=("is_wicket", "sum"))
        .sort_values("over")
    )
    runs_by_over["over_num"] = runs_by_over["over"] + (1 if runs_by_over["over"].min() == 0 else 0)
    runs_by_over["avg_runs"] = (runs_by_over["avg_runs"] * 6.0).round(2)

    wicket_dist = (
        reg[(reg["is_wicket"] == 1) & (reg["dismissal_kind"] != "none")]
        ["dismissal_kind"]
        .value_counts()
        .rename_axis("dismissal_kind")
        .reset_index(name="count")
    )

    bat_stats = compute_batting_stats(wrangled_df)
    corr_cols = ["runs", "average", "strike_rate", "fours", "sixes", "boundary_pct"]
    bat_qual = bat_stats[bat_stats["balls"] >= 300][corr_cols].dropna()
    corr_df = bat_qual.corr().round(3) if not bat_qual.empty else pd.DataFrame()

    # Team x Season win %
    decided = matches_df[~matches_df["is_no_result"]]
    t1 = decided[["season_year", "team1", "winner"]].rename(columns={"team1": "team"})
    t2 = decided[["season_year", "team2", "winner"]].rename(columns={"team2": "team"})
    app_df = pd.concat([t1, t2], ignore_index=True)
    app_df["won"] = (app_df["team"] == app_df["winner"]).astype(int)
    team_season = (
        app_df.groupby(["team", "season_year"], as_index=False)["won"]
        .mean()
        .assign(win_pct=lambda d: (d["won"] * 100.0).round(1))
    )

    # Batting phase performance (Powerplay, Middle, Death)
    bat_phase = (
        reg.groupby("match_phase", as_index=False)
        .agg(
            runs=("batsman_runs", "sum"),
            balls=("is_batter_ball", "sum"),
            fours=("is_four", "sum"),
            sixes=("is_six", "sum"),
        )
    )
    bat_phase["strike_rate"] = np.where(
        bat_phase["balls"] > 0, np.round((bat_phase["runs"] / bat_phase["balls"]) * 100.0, 2), 0.0
    )
    bat_phase["boundary_pct"] = np.where(
        bat_phase["runs"] > 0,
        np.round(((bat_phase["fours"] * 4 + bat_phase["sixes"] * 6) / bat_phase["runs"]) * 100.0, 2),
        0.0,
    )
    bat_phase["match_phase"] = pd.Categorical(bat_phase["match_phase"], categories=["Powerplay", "Middle", "Death"], ordered=True)
    bat_phase = bat_phase.sort_values("match_phase")

    # Season-wise total runs & wickets
    season_trends = (
        reg.groupby("season_year", as_index=False)
        .agg(runs=("total_runs", "sum"), wickets=("is_bowler_wicket", "sum"), sixes=("is_six", "sum"))
        .sort_values("season_year")
    )

    # Data-driven player valuation index (computed purely from real IPL stats)
    bowl_stats = compute_bowling_stats(wrangled_df)
    merged_val = bat_stats[["batter", "runs", "strike_rate", "average"]].merge(
        bowl_stats[["bowler", "wickets", "economy"]],
        left_on="batter",
        right_on="bowler",
        how="outer",
    )
    merged_val["player"] = merged_val["batter"].fillna(merged_val["bowler"])
    merged_val[["runs", "strike_rate", "wickets"]] = merged_val[["runs", "strike_rate", "wickets"]].fillna(0)
    merged_val["role"] = np.where(
        (merged_val["runs"] >= 500) & (merged_val["wickets"] >= 25),
        "All-Rounder",
        np.where(merged_val["wickets"] >= 30, "Bowler", "Batter"),
    )
    merged_val["impact_score"] = np.round(
        (merged_val["runs"] * 0.015)
        + (merged_val["wickets"] * 0.65)
        + (merged_val["strike_rate"] * 0.12),
        2,
    )
    valuation_top = (
        merged_val[["player", "role", "runs", "strike_rate", "wickets", "economy", "impact_score"]]
        .sort_values("impact_score", ascending=False)
        .head(25)
        .reset_index(drop=True)
    )

    return {
        "orange_cap": orange_cap,
        "purple_cap": purple_cap,
        "runs_by_over": runs_by_over,
        "wicket_distribution": wicket_dist,
        "batting_corr": corr_df,
        "team_season": team_season,
        "batting_phase": bat_phase,
        "season_trends": season_trends,
        "player_valuation": valuation_top,
    }
