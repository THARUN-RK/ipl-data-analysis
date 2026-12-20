"""Flask Web UI backend for IPL Cricket Data Analysis & Data Mining."""

from __future__ import annotations

import io
import logging
import os
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
from flask import Flask, Response, jsonify, request, send_from_directory

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.config import (
    APRIORI_MIN_CONFIDENCE,
    APRIORI_MIN_SUPPORT,
    COLORBLIND_PALETTE,
    DEFAULT_MIN_BALLS_BATTING,
    DEFAULT_MIN_BALLS_CLUSTERING,
    DEFAULT_MIN_OVERS_BOWLING,
    DEFAULT_MIN_RUNS_BATTING,
    OUTPUTS_DIR,
    PLAYER_IMAGES_PATH,
    TEAM_COLORS,
)
from src.data_cleaning import DatasetValidationError, run_cleaning_pipeline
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
    compute_live_win_probability,
    compute_player_context_splits,
    forecast_player_performance,
    generate_commentator_brief,
    get_auction_player_pool,
    optimize_playing_xi,
    predict_match_outcome,
    train_and_compare_match_models,
)

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
logger = logging.getLogger("ipl_web")

STATIC_DIR = Path(__file__).resolve().parent / "static"
app = Flask(__name__, static_folder=str(STATIC_DIR), static_url_path="")


@app.after_request
def _add_cors_headers(response: Response) -> Response:
    """Allow safe cross-origin API calls for deployed frontend/backend setups."""
    response.headers["Access-Control-Allow-Origin"] = "*"
    response.headers["Access-Control-Allow-Headers"] = "Content-Type,Authorization"
    response.headers["Access-Control-Allow-Methods"] = "GET,POST,OPTIONS"
    return response

# In-memory cache for loaded & wrangled datasets
_CACHE: Dict[str, Any] = {
    "loaded": False,
    "error": None,
    "matches_df": None,
    "wrangled_df": None,
    "quality_report": None,
}


def _ensure_data() -> Tuple[Optional[pd.DataFrame], Optional[pd.DataFrame], Optional[Dict[str, Any]], Optional[str]]:
    """Load, clean, and wrangle datasets once and cache in memory."""
    if not _CACHE["loaded"]:
        try:
            matches_clean, deliveries_clean, quality_report = run_cleaning_pipeline(save_outputs=False)
            matches_df, wrangled_df = wrangle_ipl_data(matches_clean, deliveries_clean, save_output=False)
            _CACHE["matches_df"] = matches_df
            _CACHE["wrangled_df"] = wrangled_df
            _CACHE["quality_report"] = quality_report
            _CACHE["error"] = None
            _CACHE["loaded"] = True
        except DatasetValidationError as exc:
            _CACHE["error"] = str(exc)
        except Exception as exc:
            logger.exception("Failed to load IPL dataset: %s", exc)
            _CACHE["error"] = "Unexpected error loading dataset. Verify CSV files in dataset/."

    return _CACHE["matches_df"], _CACHE["wrangled_df"], _CACHE["quality_report"], _CACHE["error"]


def _df_to_records(df: pd.DataFrame) -> List[Dict[str, Any]]:
    """Convert DataFrame to JSON-safe list of dicts (NaN/NaT/Inf -> None)."""
    if df is None or df.empty:
        return []
    clean = df.copy()
    for col in clean.columns:
        if pd.api.types.is_datetime64_any_dtype(clean[col]):
            clean[col] = clean[col].dt.strftime("%Y-%m-%d")
    clean = clean.replace([np.inf, -np.inf], np.nan)
    clean = clean.astype(object).where(pd.notnull(clean), None)
    return clean.to_dict(orient="records")


def _apply_filters(
    matches_df: pd.DataFrame,
    wrangled_df: pd.DataFrame,
) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """Apply season_min, season_max, teams, and venues query parameters."""
    s_min = request.args.get("season_min", type=int)
    s_max = request.args.get("season_max", type=int)
    if s_min is not None and s_max is not None and s_min > s_max:
        s_min, s_max = s_max, s_min
    teams_raw = request.args.get("teams", default="", type=str)
    venues_raw = request.args.get("venues", default="", type=str)

    teams = [t.strip() for t in teams_raw.split("|") if t.strip()]
    venues = [v.strip() for v in venues_raw.split("|") if v.strip()]

    mask = pd.Series(True, index=matches_df.index)
    if s_min is not None:
        mask &= matches_df["season_year"] >= s_min
    if s_max is not None:
        mask &= matches_df["season_year"] <= s_max
    if teams:
        mask &= matches_df["team1"].isin(teams) | matches_df["team2"].isin(teams)
    if venues:
        mask &= matches_df["venue"].isin(venues)

    matches_f = matches_df[mask].copy()
    wrangled_f = wrangled_df[wrangled_df["match_id"].isin(matches_f["match_id"])].copy()
    return matches_f, wrangled_f


@app.route("/")
def index() -> Response:
    """Serve the single-page Web UI."""
    return send_from_directory(STATIC_DIR, "index.html")


@app.route("/outputs/<path:filename>")
def serve_output_file(filename: str) -> Response:
    """Serve generated PNG charts or CSVs from outputs/."""
    return send_from_directory(OUTPUTS_DIR, filename)


@app.route("/api/meta")
def api_meta() -> Response:
    """Return dataset availability, season bounds, teams, venues, and palettes."""
    matches_df, wrangled_df, _, err = _ensure_data()
    if err or matches_df is None or wrangled_df is None:
        return jsonify({"ready": False, "error": err}), 200

    teams = sorted(pd.unique(pd.concat([matches_df["team1"], matches_df["team2"]])).tolist())
    venues = sorted(matches_df["venue"].dropna().unique().tolist())
    bat_stats = compute_batting_stats(wrangled_df)
    bowl_stats = compute_bowling_stats(wrangled_df)
    players = sorted(set(bat_stats["batter"].tolist()) | set(bowl_stats["bowler"].tolist()))
    player_images: Dict[str, str] = {}
    if PLAYER_IMAGES_PATH.exists():
        img_df = pd.read_csv(PLAYER_IMAGES_PATH)
        player_images = dict(zip(img_df["player_name"].astype(str), img_df["image_url"].astype(str)))

    return jsonify(
        {
            "ready": True,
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
        }
    )


@app.route("/api/overview")
def api_overview() -> Response:
    """Return Overview KPIs, season runs, toss split, and top franchises."""
    matches_df, wrangled_df, _, err = _ensure_data()
    if err:
        return jsonify({"error": err}), 400
    matches_f, wrangled_f = _apply_filters(matches_df, wrangled_df)
    if matches_f.empty or wrangled_f.empty:
        return jsonify({"empty": True})

    reg = wrangled_f[wrangled_f["is_super_over"] == 0]
    bat_stats = compute_batting_stats(wrangled_f)
    bowl_stats = compute_bowling_stats(wrangled_f)
    top_scorer = str(bat_stats.iloc[0]["batter"]) if not bat_stats.empty else "N/A"
    top_runs = int(bat_stats.iloc[0]["runs"]) if not bat_stats.empty else 0
    top_bowler = str(bowl_stats.iloc[0]["bowler"]) if not bowl_stats.empty else "N/A"
    top_wickets = int(bowl_stats.iloc[0]["wickets"]) if not bowl_stats.empty else 0
    total_players = len(set(bat_stats["batter"].tolist()) | set(bowl_stats["bowler"].tolist()))

    teams_count = int(pd.unique(pd.concat([matches_f["team1"], matches_f["team2"]])).size)
    total_runs = int(reg["total_runs"].sum())
    total_wickets = int(reg["is_bowler_wicket"].sum())
    total_sixes = int(reg["is_six"].sum())
    total_fours = int(reg["is_four"].sum())
    n_matches = int(matches_f["match_id"].nunique())

    m_stats = compute_match_stats(matches_f, wrangled_f)
    team_df = compute_team_stats(matches_f)
    toss_res = compute_toss_analysis(matches_f)

    return jsonify(
        {
            "empty": False,
            "kpis": {
                "matches": n_matches,
                "dls": int(matches_f["is_dls"].sum()),
                "no_result": int(matches_f["is_no_result"].sum()),
                "seasons": int(matches_f["season_year"].nunique()),
                "season_range": f"{int(matches_f['season_year'].min())}–{int(matches_f['season_year'].max())}",
                "teams": teams_count,
                "total_players": total_players,
                "total_runs": total_runs,
                "total_wickets": total_wickets,
                "avg_runs_per_match": round(total_runs / max(n_matches, 1), 1),
                "sixes": total_sixes,
                "fours": total_fours,
                "top_scorer": top_scorer,
                "top_runs": top_runs,
                "top_bowler": top_bowler,
                "top_wickets": top_wickets,
            },
            "season_summary": _df_to_records(m_stats["season_summary"]),
            "toss_decisions": _df_to_records(toss_res["decision_counts"]),
            "overall_toss_win_pct": toss_res["overall_toss_win_pct"],
            "team_wins": _df_to_records(team_df.head(10)),
            "top_batsmen_mini": _df_to_records(bat_stats.head(5)),
            "top_bowlers_mini": _df_to_records(bowl_stats.head(5)),
        }
    )


@app.route("/api/player")
def api_player() -> Response:
    """Return single-player career profile and season-by-season trend."""
    matches_df, wrangled_df, _, err = _ensure_data()
    if err:
        return jsonify({"error": err}), 400
    _, wrangled_f = _apply_filters(matches_df, wrangled_df)
    player = request.args.get("name", default="V Kohli", type=str)

    bat_stats = compute_batting_stats(wrangled_f)
    bowl_stats = compute_bowling_stats(wrangled_f)
    p_bat = bat_stats[bat_stats["batter"] == player]
    p_bowl = bowl_stats[bowl_stats["bowler"] == player]

    reg = wrangled_f[wrangled_f["is_super_over"] == 0]
    s_bat = (
        reg[reg["batter"] == player]
        .groupby("season_year", as_index=False)
        .agg(runs=("batsman_runs", "sum"), balls=("is_batter_ball", "sum"))
    )
    s_bowl = (
        reg[reg["bowler"] == player]
        .groupby("season_year", as_index=False)
        .agg(wickets=("is_bowler_wicket", "sum"))
    )

    profile = {
        "name": player,
        "matches": int(max(p_bat["matches"].iloc[0] if not p_bat.empty else 0, p_bowl["matches"].iloc[0] if not p_bowl.empty else 0)),
        "runs": int(p_bat["runs"].iloc[0]) if not p_bat.empty else 0,
        "highest_score": int(p_bat["highest_score"].iloc[0]) if not p_bat.empty else 0,
        "average": None if p_bat.empty or pd.isna(p_bat["average"].iloc[0]) else float(p_bat["average"].iloc[0]),
        "strike_rate": float(p_bat["strike_rate"].iloc[0]) if not p_bat.empty else 0.0,
        "fours": int(p_bat["fours"].iloc[0]) if not p_bat.empty else 0,
        "sixes": int(p_bat["sixes"].iloc[0]) if not p_bat.empty else 0,
        "fifties": int(p_bat["fifties"].iloc[0]) if not p_bat.empty else 0,
        "hundreds": int(p_bat["hundreds"].iloc[0]) if not p_bat.empty else 0,
        "wickets": int(p_bowl["wickets"].iloc[0]) if not p_bowl.empty else 0,
        "economy": float(p_bowl["economy"].iloc[0]) if not p_bowl.empty else None,
        "bowling_average": None if p_bowl.empty or pd.isna(p_bowl["average"].iloc[0]) else float(p_bowl["average"].iloc[0]),
        "bowling_strike_rate": None if p_bowl.empty or pd.isna(p_bowl["strike_rate"].iloc[0]) else float(p_bowl["strike_rate"].iloc[0]),
        "best_figures": str(p_bowl["best_figures"].iloc[0]) if not p_bowl.empty and p_bowl["best_figures"].iloc[0] else None,
        "overs": float(p_bowl["overs"].iloc[0]) if not p_bowl.empty else 0.0,
    }
    return jsonify(
        {
            "profile": profile,
            "season_batting": _df_to_records(s_bat),
            "season_bowling": _df_to_records(s_bowl),
        }
    )


@app.route("/api/h2h")
def api_h2h() -> Response:
    """Return Head-to-Head comparison for 2 batters or 2 teams."""
    matches_df, wrangled_df, _, err = _ensure_data()
    if err:
        return jsonify({"error": err}), 400
    matches_f, wrangled_f = _apply_filters(matches_df, wrangled_df)
    mode = request.args.get("mode", default="batters", type=str)
    a = request.args.get("a", default="", type=str)
    b = request.args.get("b", default="", type=str)

    if mode == "batters":
        bat_stats = compute_batting_stats(wrangled_f)
        ra = bat_stats[bat_stats["batter"] == a]
        rb = bat_stats[bat_stats["batter"] == b]
        if ra.empty or rb.empty:
            return jsonify({"empty": True})
        return jsonify({"empty": False, "mode": "batters", "a": _df_to_records(ra)[0], "b": _df_to_records(rb)[0]})

    team_stats = compute_team_stats(matches_f)
    ra = team_stats[team_stats["team"] == a]
    rb = team_stats[team_stats["team"] == b]
    if ra.empty or rb.empty:
        return jsonify({"empty": True})
    h2h_m = matches_f[
        (~matches_f["is_no_result"])
        & (((matches_f["team1"] == a) & (matches_f["team2"] == b)) | ((matches_f["team1"] == b) & (matches_f["team2"] == a)))
    ]
    return jsonify(
        {
            "empty": False,
            "mode": "teams",
            "a": _df_to_records(ra)[0],
            "b": _df_to_records(rb)[0],
            "h2h_total": int(len(h2h_m)),
            "a_h2h_wins": int((h2h_m["winner"] == a).sum()),
            "b_h2h_wins": int((h2h_m["winner"] == b).sum()),
        }
    )


@app.route("/api/batting")
def api_batting() -> Response:
    """Return top batting leaderboards."""
    matches_df, wrangled_df, _, err = _ensure_data()
    if err:
        return jsonify({"error": err}), 400
    _, wrangled_f = _apply_filters(matches_df, wrangled_df)
    if wrangled_f.empty:
        return jsonify({"empty": True})
    min_runs = request.args.get("min_runs", default=DEFAULT_MIN_RUNS_BATTING, type=int)
    min_balls = request.args.get("min_balls", default=DEFAULT_MIN_BALLS_BATTING, type=int)
    tables = get_top_batting_tables(wrangled_f, min_runs=min_runs, min_balls=min_balls, top_n=10)
    extra = compute_extra_analytics(matches_df, wrangled_f)
    bat_stats = compute_batting_stats(wrangled_f)
    most_hundreds = bat_stats.sort_values(["hundreds", "fifties", "runs"], ascending=False).head(10)
    return jsonify(
        {
            "empty": False,
            **{k: _df_to_records(v) for k, v in tables.items()},
            "most_hundreds": _df_to_records(most_hundreds),
            "orange_cap": _df_to_records(extra["orange_cap"]),
            "runs_by_over": _df_to_records(extra["runs_by_over"]),
            "batting_phase": _df_to_records(extra["batting_phase"]),
            "season_trends": _df_to_records(extra["season_trends"]),
        }
    )


@app.route("/api/bowling")
def api_bowling() -> Response:
    """Return top bowling leaderboards & phase economy."""
    matches_df, wrangled_df, _, err = _ensure_data()
    if err:
        return jsonify({"error": err}), 400
    _, wrangled_f = _apply_filters(matches_df, wrangled_df)
    if wrangled_f.empty:
        return jsonify({"empty": True})
    min_overs = request.args.get("min_overs", default=DEFAULT_MIN_OVERS_BOWLING, type=int)
    tables = get_top_bowling_tables(wrangled_f, min_overs=min_overs, top_n=10)
    extra = compute_extra_analytics(matches_df, wrangled_f)

    reg = wrangled_f[wrangled_f["is_super_over"] == 0]
    phase_df = (
        reg.groupby("match_phase", as_index=False)
        .agg(runs=("bowler_runs", "sum"), legal_balls=("is_legal_delivery", "sum"), wickets=("is_bowler_wicket", "sum"))
    )
    phase_df["economy"] = np.round(phase_df["runs"] / (phase_df["legal_balls"] / 6.0), 2)
    phase_order = ["Powerplay", "Middle", "Death"]
    phase_df["match_phase"] = pd.Categorical(phase_df["match_phase"], categories=phase_order, ordered=True)
    phase_df = phase_df.sort_values("match_phase")

    return jsonify(
        {
            "empty": False,
            **{k: _df_to_records(v) for k, v in tables.items()},
            "phase_economy": _df_to_records(phase_df),
            "purple_cap": _df_to_records(extra["purple_cap"]),
            "wicket_distribution": _df_to_records(extra["wicket_distribution"]),
            "season_trends": _df_to_records(extra["season_trends"]),
        }
    )


@app.route("/api/teams")
def api_teams() -> Response:
    """Return team standings, titles, toss impact, and home/away splits."""
    matches_df, wrangled_df, _, err = _ensure_data()
    if err:
        return jsonify({"error": err}), 400
    matches_f, wrangled_f = _apply_filters(matches_df, wrangled_df)
    if matches_f.empty:
        return jsonify({"empty": True})

    extra = compute_extra_analytics(matches_f, wrangled_f)
    return jsonify(
        {
            "empty": False,
            "standings": _df_to_records(compute_team_stats(matches_f)),
            "champions": _df_to_records(compute_season_winners(matches_f)),
            "toss": {
                "decisions": _df_to_records(compute_toss_analysis(matches_f)["decision_counts"]),
                "overall_win_pct": compute_toss_analysis(matches_f)["overall_toss_win_pct"],
            },
            "home_away": _df_to_records(compute_home_away_stats(matches_f)),
            "team_season": _df_to_records(extra["team_season"]),
        }
    )


@app.route("/api/matches")
def api_matches() -> Response:
    """Return venue stats, highest-scoring matches, winning margins, and season summary."""
    matches_df, wrangled_df, _, err = _ensure_data()
    if err:
        return jsonify({"error": err}), 400
    matches_f, wrangled_f = _apply_filters(matches_df, wrangled_df)
    if matches_f.empty or wrangled_f.empty:
        return jsonify({"empty": True})

    m_stats = compute_match_stats(matches_f, wrangled_f)
    decided = matches_f[~matches_f["is_no_result"]]
    runs_margins = decided[decided["result"] == "runs"]["result_margin"].dropna().tolist() if "result_margin" in decided.columns else []
    wkts_margins = decided[decided["result"] == "wickets"]["result_margin"].dropna().tolist() if "result_margin" in decided.columns else []

    hist_cols = [c for c in ["match_id", "date", "season_year", "team1", "team2", "venue", "toss_winner", "toss_decision", "winner", "result", "result_margin"] if c in matches_f.columns]
    return jsonify(
        {
            "empty": False,
            "venue_stats": _df_to_records(m_stats["venue_stats"]),
            "highest_scoring": _df_to_records(m_stats["highest_scoring_matches"]),
            "season_summary": _df_to_records(m_stats["season_summary"]),
            "season_winners": _df_to_records(m_stats["season_winners"]),
            "runs_margins": runs_margins,
            "wkts_margins": wkts_margins,
            "match_history": _df_to_records(matches_f[hist_cols].sort_values(["season_year", "match_id"], ascending=[False, False]).head(200)),
        }
    )


@app.route("/api/mining")
def api_mining() -> Response:
    """Run K-Means, Decision Tree, and Apriori on the filtered dataset."""
    matches_df, wrangled_df, _, err = _ensure_data()
    if err:
        return jsonify({"error": err}), 400
    matches_f, wrangled_f = _apply_filters(matches_df, wrangled_df)
    if matches_f.empty or wrangled_f.empty:
        return jsonify({"empty": True})

    k_val = request.args.get("k", default=4, type=int)
    min_balls = request.args.get("min_balls", default=DEFAULT_MIN_BALLS_CLUSTERING, type=int)
    max_depth = request.args.get("max_depth", default=5, type=int)
    min_sup = request.args.get("min_support", default=APRIORI_MIN_SUPPORT, type=float)
    min_conf = request.args.get("min_confidence", default=APRIORI_MIN_CONFIDENCE, type=float)

    km = run_kmeans_player_clustering(wrangled_f, min_balls=min_balls, n_clusters=k_val)
    dt = run_decision_tree_match_prediction(matches_f, max_depth=max_depth)
    ap = run_apriori_association_rules(wrangled_f, min_support=min_sup, min_confidence=min_conf)
    corr_df = compute_extra_analytics(matches_f, wrangled_f)["batting_corr"]

    return jsonify(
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
            "correlation": {
                "cols": list(corr_df.columns),
                "z": corr_df.values.tolist(),
            } if not corr_df.empty else {"cols": [], "z": []},
            "player_valuation": _df_to_records(compute_extra_analytics(matches_f, wrangled_f)["player_valuation"]),
        }
    )


@app.route("/api/quality")
def api_quality() -> Response:
    """Return data wrangling before/after audit, dtypes, completeness, and sanity checks."""
    matches_df, wrangled_df, quality_report, err = _ensure_data()
    if err:
        return jsonify({"error": err}), 400
    m_comp = round(float((1.0 - matches_df.isna().mean().mean()) * 100.0), 2)
    w_comp = round(float((1.0 - wrangled_df.isna().mean().mean()) * 100.0), 2)
    dtypes_m = [{"column": str(c), "dtype": str(t)} for c, t in matches_df.dtypes.items()]
    return jsonify(
        {
            "quality_report": quality_report,
            "sanity_checks": compute_sanity_checks(matches_df, wrangled_df),
            "completeness_matches": m_comp,
            "completeness_wrangled": w_comp,
            "dtypes_matches": dtypes_m,
        }
    )


@app.route("/api/preview")
def api_preview() -> Response:
    """Return filtered matches/deliveries preview and descriptive stats."""
    matches_df, wrangled_df, _, err = _ensure_data()
    if err:
        return jsonify({"error": err}), 400
    matches_f, wrangled_f = _apply_filters(matches_df, wrangled_df)
    limit = request.args.get("limit", default=100, type=int)

    m_desc = matches_f.describe().T.reset_index().rename(columns={"index": "column"}).round(2)
    return jsonify(
        {
            "matches_count": int(len(matches_f)),
            "deliveries_count": int(len(wrangled_f)),
            "matches": _df_to_records(matches_f.head(limit)),
            "deliveries": _df_to_records(wrangled_f.head(limit)),
            "matches_describe": _df_to_records(m_desc),
        }
    )


@app.route("/api/export/<dataset_type>")
def api_export(dataset_type: str) -> Response:
    """Download filtered tables as CSV."""
    matches_df, wrangled_df, _, err = _ensure_data()
    if err:
        return jsonify({"error": err}), 400
    matches_f, wrangled_f = _apply_filters(matches_df, wrangled_df)

    if dataset_type == "matches":
        df = matches_f
    elif dataset_type == "batting":
        df = compute_batting_stats(wrangled_f)
    elif dataset_type == "bowling":
        df = compute_bowling_stats(wrangled_f)
    elif dataset_type == "teams":
        df = compute_team_stats(matches_f)
    elif dataset_type == "apriori":
        df = run_apriori_association_rules(wrangled_f).get("rules", pd.DataFrame())
    else:
        return jsonify({"error": "Unknown export type"}), 404

    buf = io.StringIO()
    df.to_csv(buf, index=False)
    return Response(
        buf.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": f"attachment; filename=ipl_{dataset_type}.csv"},
    )


@app.route("/api/intel/models")
def api_intel_models() -> Response:
    matches_df, _, _, err = _ensure_data()
    if err:
        return jsonify({"error": err}), 400
    bundle = _CACHE.get("model_bundle")
    if bundle is None:
        bundle = train_and_compare_match_models(matches_df)
        _CACHE["model_bundle"] = bundle
    return jsonify({k: v for k, v in bundle.items() if k != "best_pipeline"})


@app.route("/api/intel/predict")
def api_intel_predict() -> Response:
    matches_df, _, _, err = _ensure_data()
    if err:
        return jsonify({"error": err}), 400
    t1 = request.args.get("team1", default="Mumbai Indians")
    t2 = request.args.get("team2", default="Chennai Super Kings")
    venue = request.args.get("venue", default="Wankhede Stadium")
    tw = request.args.get("toss_winner", default=t1)
    td = request.args.get("toss_decision", default="field")
    bundle = _CACHE.get("model_bundle")
    if bundle is None:
        bundle = train_and_compare_match_models(matches_df)
        _CACHE["model_bundle"] = bundle
    return jsonify(predict_match_outcome(matches_df, t1, t2, venue, tw, td, bundle))


@app.route("/api/intel/matchup")
def api_intel_matchup() -> Response:
    _, wrangled_df, _, err = _ensure_data()
    if err:
        return jsonify({"error": err}), 400
    batter = request.args.get("batter", default="V Kohli")
    bowler = request.args.get("bowler", default="JJ Bumrah")
    return jsonify(compute_batter_vs_bowler(wrangled_df, batter, bowler))


@app.route("/api/intel/player_splits")
def api_intel_player_splits() -> Response:
    _, wrangled_df, _, err = _ensure_data()
    if err:
        return jsonify({"error": err}), 400
    name = request.args.get("name", default="V Kohli")
    return jsonify(compute_player_context_splits(wrangled_df, name))


@app.route("/api/intel/auction")
def api_intel_auction() -> Response:
    _, wrangled_df, _, err = _ensure_data()
    if err:
        return jsonify({"error": err}), 400
    return jsonify(get_auction_player_pool(wrangled_df, top_n=80))


@app.route("/api/intel/live")
def api_intel_live() -> Response:
    target = request.args.get("target", default=185, type=int)
    score = request.args.get("score", default=110, type=int)
    wickets = request.args.get("wickets", default=3, type=int)
    balls = request.args.get("balls", default=78, type=int)
    return jsonify(compute_live_win_probability(target, score, wickets, balls))


@app.route("/api/intel/commentary")
def api_intel_commentary() -> Response:
    matches_df, wrangled_df, _, err = _ensure_data()
    if err:
        return jsonify({"error": err}), 400
    batter = request.args.get("batter", default="V Kohli")
    bowler = request.args.get("bowler", default="JJ Bumrah")
    venue = request.args.get("venue", default="M. Chinnaswamy Stadium")
    return jsonify(generate_commentator_brief(matches_df, wrangled_df, batter, bowler, venue))


@app.route("/api/intel/xi")
def api_intel_xi() -> Response:
    _, wrangled_df, _, err = _ensure_data()
    if err:
        return jsonify({"error": err}), 400
    team = request.args.get("team", default="")
    return jsonify(optimize_playing_xi(wrangled_df, team or None))


@app.route("/api/intel/forecast")
def api_intel_forecast() -> Response:
    _, wrangled_df, _, err = _ensure_data()
    if err:
        return jsonify({"error": err}), 400
    player = request.args.get("player", default="V Kohli")
    return jsonify(forecast_player_performance(wrangled_df, player))


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    host = "0.0.0.0" if "PORT" in os.environ else "127.0.0.1"
    print(f"\n  IPL Web UI running at: http://{host}:{port}\n")
    app.run(host=host, port=port, debug=False)
