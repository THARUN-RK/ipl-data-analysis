"""Export pre-computed JSON snapshots to data/ for static GitHub Pages hosting."""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any, Dict

import numpy as np
import pandas as pd

from src.config import (
    APRIORI_MIN_CONFIDENCE,
    APRIORI_MIN_SUPPORT,
    BASE_DIR,
    COLORBLIND_PALETTE,
    DEFAULT_MIN_BALLS_BATTING,
    DEFAULT_MIN_BALLS_CLUSTERING,
    DEFAULT_MIN_OVERS_BOWLING,
    DEFAULT_MIN_RUNS_BATTING,
    PLAYER_IMAGES_PATH,
    TEAM_COLORS,
)
from src.data_cleaning import run_cleaning_pipeline
from src.data_mining import (
    compute_batting_stats,
    compute_bowling_stats,
    compute_extra_analytics,
    compute_home_away_stats,
    compute_match_stats,
    compute_season_winners,
    compute_team_stats,
    compute_toss_analysis,
    get_top_batting_tables,
    get_top_bowling_tables,
    run_apriori_association_rules,
    run_decision_tree_match_prediction,
    run_kmeans_player_clustering,
)
from src.data_wrangling import compute_sanity_checks, wrangle_ipl_data
from src.intelligence_engine import (
    compute_batter_vs_bowler,
    compute_player_context_splits,
    forecast_player_performance,
    get_auction_player_pool,
    optimize_playing_xi,
    predict_match_outcome,
    train_and_compare_match_models,
)

logger = logging.getLogger(__name__)
STATIC_DATA_DIR: Path = BASE_DIR / "data"


def _df_to_records(df: pd.DataFrame) -> list[dict[str, Any]]:
    if df is None or df.empty:
        return []
    clean = df.copy()
    for col in clean.columns:
        if pd.api.types.is_datetime64_any_dtype(clean[col]):
            clean[col] = clean[col].dt.strftime("%Y-%m-%d")
    clean = clean.replace([np.inf, -np.inf], np.nan)
    clean = clean.astype(object).where(pd.notnull(clean), None)
    return clean.to_dict(orient="records")


def _write_json(filename: str, payload: Dict[str, Any]) -> None:
    STATIC_DATA_DIR.mkdir(parents=True, exist_ok=True)
    with open(STATIC_DATA_DIR / filename, "w", encoding="utf-8") as f:
        json.dump(payload, f, separators=(",", ":"), default=str)


def export_all_static_json() -> Path:
    """Run pipeline and write static JSON files to data/ for GitHub Pages."""
    matches_clean, deliveries_clean, quality_report = run_cleaning_pipeline(save_outputs=False)
    matches_df, wrangled_df = wrangle_ipl_data(matches_clean, deliveries_clean, save_output=False)

    reg = wrangled_df[wrangled_df["is_super_over"] == 0]
    bat_stats = compute_batting_stats(wrangled_df)
    bowl_stats = compute_bowling_stats(wrangled_df)
    teams = sorted(pd.unique(pd.concat([matches_df["team1"], matches_df["team2"]])).tolist())
    venues = sorted(matches_df["venue"].dropna().unique().tolist())
    players = sorted(set(bat_stats["batter"].tolist()) | set(bowl_stats["bowler"].tolist()))
    player_images: Dict[str, str] = {}
    if PLAYER_IMAGES_PATH.exists():
        img_df = pd.read_csv(PLAYER_IMAGES_PATH)
        player_images = dict(zip(img_df["player_name"].astype(str), img_df["image_url"].astype(str)))

    _write_json(
        "meta.json",
        {
            "ready": True,
            "static_mode": True,
            "min_season": int(matches_df["season_year"].min()),
            "max_season": int(matches_df["season_year"].max()),
            "teams": teams,
            "venues": venues,
            "players": players,
            "player_images": player_images,
            "team_colors": TEAM_COLORS,
            "colorblind_palette": COLORBLIND_PALETTE,
            "defaults": {
                "min_runs": DEFAULT_MIN_RUNS_BATTING,
                "min_balls": DEFAULT_MIN_BALLS_BATTING,
                "min_overs": DEFAULT_MIN_OVERS_BOWLING,
            },
        },
    )

    m_stats = compute_match_stats(matches_df, wrangled_df)
    team_df = compute_team_stats(matches_df)
    toss_res = compute_toss_analysis(matches_df)
    extra = compute_extra_analytics(matches_df, wrangled_df)
    n_matches = int(matches_df["match_id"].nunique())
    total_runs = int(reg["total_runs"].sum())

    _write_json(
        "overview.json",
        {
            "empty": False,
            "kpis": {
                "matches": n_matches,
                "dls": int(matches_df["is_dls"].sum()),
                "no_result": int(matches_df["is_no_result"].sum()),
                "seasons": int(matches_df["season_year"].nunique()),
                "season_range": f"{int(matches_df['season_year'].min())}–{int(matches_df['season_year'].max())}",
                "teams": len(teams),
                "total_players": len(players),
                "total_runs": total_runs,
                "total_wickets": int(reg["is_bowler_wicket"].sum()),
                "avg_runs_per_match": round(total_runs / max(n_matches, 1), 1),
                "sixes": int(reg["is_six"].sum()),
                "fours": int(reg["is_four"].sum()),
                "top_scorer": str(bat_stats.iloc[0]["batter"]) if not bat_stats.empty else "N/A",
                "top_runs": int(bat_stats.iloc[0]["runs"]) if not bat_stats.empty else 0,
                "top_bowler": str(bowl_stats.iloc[0]["bowler"]) if not bowl_stats.empty else "N/A",
                "top_wickets": int(bowl_stats.iloc[0]["wickets"]) if not bowl_stats.empty else 0,
            },
            "season_summary": _df_to_records(m_stats["season_summary"]),
            "toss_decisions": _df_to_records(toss_res["decision_counts"]),
            "overall_toss_win_pct": toss_res["overall_toss_win_pct"],
            "team_wins": _df_to_records(team_df.head(10)),
            "top_batsmen_mini": _df_to_records(bat_stats.head(5)),
            "top_bowlers_mini": _df_to_records(bowl_stats.head(5)),
        },
    )

    # Precompute player profiles + season trends
    s_bat_all = reg.groupby(["batter", "season_year"], as_index=False).agg(
        runs=("batsman_runs", "sum"), balls=("is_batter_ball", "sum")
    )
    s_bowl_all = reg.groupby(["bowler", "season_year"], as_index=False).agg(
        wickets=("is_bowler_wicket", "sum")
    )
    bat_map = {r["batter"]: r for r in _df_to_records(bat_stats)}
    bowl_map = {r["bowler"]: r for r in _df_to_records(bowl_stats)}
    s_bat_map: Dict[str, list] = {}
    for r in _df_to_records(s_bat_all):
        s_bat_map.setdefault(r["batter"], []).append({"season_year": r["season_year"], "runs": r["runs"], "balls": r["balls"]})
    s_bowl_map: Dict[str, list] = {}
    for r in _df_to_records(s_bowl_all):
        s_bowl_map.setdefault(r["bowler"], []).append({"season_year": r["season_year"], "wickets": r["wickets"]})

    player_profiles: Dict[str, Any] = {}
    for p in players:
        pb = bat_map.get(p, {})
        pw = bowl_map.get(p, {})
        player_profiles[p] = {
            "profile": {
                "name": p,
                "matches": int(max(pb.get("matches", 0) or 0, pw.get("matches", 0) or 0)),
                "runs": pb.get("runs", 0),
                "highest_score": pb.get("highest_score", 0),
                "average": pb.get("average"),
                "strike_rate": pb.get("strike_rate", 0.0),
                "fours": pb.get("fours", 0),
                "sixes": pb.get("sixes", 0),
                "fifties": pb.get("fifties", 0),
                "hundreds": pb.get("hundreds", 0),
                "wickets": pw.get("wickets", 0),
                "economy": pw.get("economy"),
                "bowling_average": pw.get("average"),
                "bowling_strike_rate": pw.get("strike_rate"),
                "best_figures": pw.get("best_figures"),
                "overs": pw.get("overs", 0.0),
            },
            "season_batting": s_bat_map.get(p, []),
            "season_bowling": s_bowl_map.get(p, []),
        }
    _write_json("players.json", {"profiles": player_profiles, "batting_all": bat_map})

    bat_tables = get_top_batting_tables(wrangled_df)
    most_hundreds = bat_stats.sort_values(["hundreds", "fifties", "runs"], ascending=False).head(10)
    _write_json(
        "batting.json",
        {
            "empty": False,
            **{k: _df_to_records(v) for k, v in bat_tables.items()},
            "most_hundreds": _df_to_records(most_hundreds),
            "orange_cap": _df_to_records(extra["orange_cap"]),
            "runs_by_over": _df_to_records(extra["runs_by_over"]),
            "batting_phase": _df_to_records(extra["batting_phase"]),
            "season_trends": _df_to_records(extra["season_trends"]),
        },
    )

    bowl_tables = get_top_bowling_tables(wrangled_df)
    phase_df = reg.groupby("match_phase", as_index=False).agg(
        runs=("bowler_runs", "sum"), legal_balls=("is_legal_delivery", "sum"), wickets=("is_bowler_wicket", "sum")
    )
    phase_df["economy"] = np.round(phase_df["runs"] / (phase_df["legal_balls"] / 6.0), 2)
    phase_df["match_phase"] = pd.Categorical(phase_df["match_phase"], categories=["Powerplay", "Middle", "Death"], ordered=True)
    phase_df = phase_df.sort_values("match_phase")
    _write_json(
        "bowling.json",
        {
            "empty": False,
            **{k: _df_to_records(v) for k, v in bowl_tables.items()},
            "phase_economy": _df_to_records(phase_df),
            "purple_cap": _df_to_records(extra["purple_cap"]),
            "wicket_distribution": _df_to_records(extra["wicket_distribution"]),
            "season_trends": _df_to_records(extra["season_trends"]),
        },
    )

    _write_json(
        "teams.json",
        {
            "empty": False,
            "standings": _df_to_records(team_df),
            "champions": _df_to_records(compute_season_winners(matches_df)),
            "toss": {"decisions": _df_to_records(toss_res["decision_counts"]), "overall_win_pct": toss_res["overall_toss_win_pct"]},
            "home_away": _df_to_records(compute_home_away_stats(matches_df)),
            "team_season": _df_to_records(extra["team_season"]),
        },
    )

    decided = matches_df[~matches_df["is_no_result"]]
    runs_margins = decided[decided["result"] == "runs"]["result_margin"].dropna().tolist() if "result_margin" in decided.columns else []
    wkts_margins = decided[decided["result"] == "wickets"]["result_margin"].dropna().tolist() if "result_margin" in decided.columns else []
    hist_cols = [c for c in ["match_id", "date", "season_year", "team1", "team2", "venue", "toss_winner", "toss_decision", "winner", "result", "result_margin"] if c in matches_df.columns]
    _write_json(
        "matches.json",
        {
            "empty": False,
            "venue_stats": _df_to_records(m_stats["venue_stats"]),
            "highest_scoring": _df_to_records(m_stats["highest_scoring_matches"]),
            "season_summary": _df_to_records(m_stats["season_summary"]),
            "season_winners": _df_to_records(m_stats["season_winners"]),
            "runs_margins": runs_margins,
            "wkts_margins": wkts_margins,
            "match_history": _df_to_records(matches_df[hist_cols].sort_values(["season_year", "match_id"], ascending=[False, False]).head(200)),
        },
    )

    km = run_kmeans_player_clustering(wrangled_df, min_balls=DEFAULT_MIN_BALLS_CLUSTERING, n_clusters=4)
    dt = run_decision_tree_match_prediction(matches_df, max_depth=5)
    ap = run_apriori_association_rules(wrangled_df, min_support=APRIORI_MIN_SUPPORT, min_confidence=APRIORI_MIN_CONFIDENCE)
    corr_df = extra["batting_corr"]
    _write_json(
        "mining.json",
        {
            "empty": False,
            "kmeans": {
                "optimal_k": km["optimal_k"],
                "error": km["error"],
                "elbow": _df_to_records(km["elbow_df"]),
                "players": _df_to_records(km["clustered_players"]),
                "summary": _df_to_records(km["cluster_summary"]),
            },
            "decision_tree": {
                **{k: v for k, v in dt.items() if k != "feature_importance"},
                "feature_importance": _df_to_records(dt["feature_importance"]) if "feature_importance" in dt else [],
            },
            "apriori": {
                "error": ap.get("error"),
                "top_rules": _df_to_records(ap.get("top_rules", pd.DataFrame())),
                "rules": _df_to_records(ap.get("rules", pd.DataFrame())),
                "transactions_count": ap.get("transactions_count", 0),
            },
            "correlation": {"cols": list(corr_df.columns), "z": corr_df.values.tolist()} if not corr_df.empty else {"cols": [], "z": []},
            "player_valuation": _df_to_records(extra["player_valuation"]),
        },
    )

    m_comp = round(float((1.0 - matches_df.isna().mean().mean()) * 100.0), 2)
    w_comp = round(float((1.0 - wrangled_df.isna().mean().mean()) * 100.0), 2)
    dtypes_m = [{"column": str(c), "dtype": str(t)} for c, t in matches_df.dtypes.items()]
    _write_json(
        "quality.json",
        {
            "quality_report": quality_report,
            "sanity_checks": compute_sanity_checks(matches_df, wrangled_df),
            "completeness_matches": m_comp,
            "completeness_wrangled": w_comp,
            "dtypes_matches": dtypes_m,
        },
    )

    m_desc = matches_df.describe().T.reset_index().rename(columns={"index": "column"}).round(2)
    _write_json(
        "preview.json",
        {
            "matches_count": int(len(matches_df)),
            "deliveries_count": int(len(wrangled_df)),
            "matches": _df_to_records(matches_df.head(50)),
            "deliveries": _df_to_records(wrangled_df.head(50)),
            "matches_describe": _df_to_records(m_desc),
        },
    )

    bundle = train_and_compare_match_models(matches_df)
    sample_pred = predict_match_outcome(matches_df, "Mumbai Indians", "Chennai Super Kings", "Wankhede Stadium", "Mumbai Indians", "field", bundle)

    decided_m = matches_df[~matches_df["is_no_result"]].sort_values(["date", "match_id"])
    team_form_map: Dict[str, float] = {}
    for t in teams:
        rec = decided_m[(decided_m["team1"] == t) | (decided_m["team2"] == t)].tail(10)
        team_form_map[t] = round(float((rec["winner"] == t).mean() * 100.0), 1) if not rec.empty else 50.0

    h2h_map: Dict[str, Dict[str, int]] = {}
    for _, mr in decided_m.iterrows():
        t1, t2, w = str(mr["team1"]), str(mr["team2"]), str(mr["winner"])
        key = "||".join(sorted([t1, t2]))
        entry = h2h_map.setdefault(key, {t1: 0, t2: 0, "total": 0})
        entry["total"] += 1
        if w in entry:
            entry[w] += 1

    _write_json(
        "intelligence.json",
        {
            "models": {k: v for k, v in bundle.items() if k != "best_pipeline"},
            "sample_prediction": sample_pred,
            "team_form": team_form_map,
            "team_h2h": h2h_map,
            "sample_matchup": compute_batter_vs_bowler(wrangled_df, "V Kohli", "JJ Bumrah"),
            "sample_splits": compute_player_context_splits(wrangled_df, "V Kohli"),
            "auction": get_auction_player_pool(wrangled_df, top_n=80),
            "playing_xi": optimize_playing_xi(wrangled_df, None),
            "sample_forecast": forecast_player_performance(wrangled_df, "V Kohli"),
        },
    )

    logger.info("Exported static JSON snapshot to %s", STATIC_DATA_DIR)
    return STATIC_DATA_DIR


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    print("Exported static JSON to:", export_all_static_json())
