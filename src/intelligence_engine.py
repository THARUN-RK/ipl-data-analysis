"""IPL Franchise Intelligence Engine: Match Prediction, Matchups, Auction, Live Win Prob, XI Optimizer & Forecasting."""

from __future__ import annotations

import logging
import math
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import GradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.metrics import (
    accuracy_score,
    brier_score_loss,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.tree import DecisionTreeClassifier

from src.config import RANDOM_STATE
from src.data_mining import compute_batting_stats, compute_bowling_stats

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Module 2: Advanced Player Comparison & Batter vs Bowler Matchup
# ---------------------------------------------------------------------------
def compute_batter_vs_bowler(
    wrangled_df: pd.DataFrame,
    batter: str,
    bowler: str,
) -> Dict[str, Any]:
    """Compute delivery-level Batter vs Bowler matchup statistics."""
    reg = wrangled_df[wrangled_df["is_super_over"] == 0]
    sub = reg[(reg["batter"] == batter) & (reg["bowler"] == bowler)]
    if sub.empty:
        return {
            "batter": batter,
            "bowler": bowler,
            "balls": 0,
            "runs": 0,
            "dismissals": 0,
            "strike_rate": 0.0,
            "dot_pct": 0.0,
            "boundary_pct": 0.0,
            "fours": 0,
            "sixes": 0,
            "note": "No historical IPL deliveries found for this matchup.",
        }

    balls = int(sub["is_batter_ball"].sum())
    runs = int(sub["batsman_runs"].sum())
    dismissals = int(sub["is_bowler_wicket"].sum())
    dots = int(sub["is_dot_ball"].sum())
    fours = int(sub["is_four"].sum())
    sixes = int(sub["is_six"].sum())
    bnd_runs = fours * 4 + sixes * 6

    return {
        "batter": batter,
        "bowler": bowler,
        "balls": balls,
        "runs": runs,
        "dismissals": dismissals,
        "strike_rate": round((runs / balls) * 100.0, 2) if balls > 0 else 0.0,
        "dot_pct": round((dots / max(len(sub), 1)) * 100.0, 2),
        "boundary_pct": round((bnd_runs / runs) * 100.0, 2) if runs > 0 else 0.0,
        "fours": fours,
        "sixes": sixes,
        "note": "Small sample (< 6 balls); interpret cautiously." if balls < 6 else "Sufficient delivery-level sample.",
    }


def compute_player_context_splits(
    wrangled_df: pd.DataFrame,
    player_name: str,
) -> Dict[str, Any]:
    """Compute recent form (last 5/10/20 matches), phase splits, and top venues/opponents."""
    reg = wrangled_df[(wrangled_df["is_super_over"] == 0) & (wrangled_df["batter"] == player_name)].copy()
    if reg.empty:
        return {"recent_form": [], "phase_splits": [], "top_venues": [], "vs_opponents": []}

    match_scores = (
        reg.groupby(["match_id", "date", "season_year", "bowling_team", "venue"], as_index=False)
        .agg(runs=("batsman_runs", "sum"), balls=("is_batter_ball", "sum"))
        .sort_values(["date", "match_id"], ascending=[False, False])
    )
    match_scores["sr"] = np.where(
        match_scores["balls"] > 0, np.round((match_scores["runs"] / match_scores["balls"]) * 100.0, 1), 0.0
    )

    recent_summary = []
    for n in (5, 10, 20):
        sl = match_scores.head(n)
        tot_r = int(sl["runs"].sum())
        tot_b = int(sl["balls"].sum())
        recent_summary.append(
            {
                "window": f"Last {n} Matches",
                "innings": len(sl),
                "runs": tot_r,
                "avg_runs": round(tot_r / max(len(sl), 1), 1),
                "strike_rate": round((tot_r / tot_b) * 100.0, 1) if tot_b > 0 else 0.0,
            }
        )

    phase_df = (
        reg.groupby("match_phase", as_index=False)
        .agg(runs=("batsman_runs", "sum"), balls=("is_batter_ball", "sum"), fours=("is_four", "sum"), sixes=("is_six", "sum"))
    )
    phase_df["strike_rate"] = np.where(phase_df["balls"] > 0, np.round((phase_df["runs"] / phase_df["balls"]) * 100.0, 1), 0.0)

    venue_df = (
        reg.groupby("venue", as_index=False)
        .agg(matches=("match_id", "nunique"), runs=("batsman_runs", "sum"), balls=("is_batter_ball", "sum"))
        .sort_values("runs", ascending=False)
        .head(8)
    )
    venue_df["strike_rate"] = np.where(venue_df["balls"] > 0, np.round((venue_df["runs"] / venue_df["balls"]) * 100.0, 1), 0.0)

    opp_df = (
        reg.groupby("bowling_team", as_index=False)
        .agg(matches=("match_id", "nunique"), runs=("batsman_runs", "sum"), balls=("is_batter_ball", "sum"))
        .sort_values("runs", ascending=False)
        .head(10)
    )
    opp_df["strike_rate"] = np.where(opp_df["balls"] > 0, np.round((opp_df["runs"] / opp_df["balls"]) * 100.0, 1), 0.0)

    return {
        "recent_form": recent_summary,
        "phase_splits": phase_df.to_dict(orient="records"),
        "top_venues": venue_df.to_dict(orient="records"),
        "vs_opponents": opp_df.to_dict(orient="records"),
    }


# ---------------------------------------------------------------------------
# Module 1: AI-Powered Match Winner Prediction (Multi-Model Comparison)
# ---------------------------------------------------------------------------
def _build_prematch_dataset(matches_df: pd.DataFrame) -> pd.DataFrame:
    """Engineer strictly pre-match features chronologically with zero target leakage."""
    decided = matches_df[~matches_df["is_no_result"]].sort_values(["date", "match_id"]).reset_index(drop=True).copy()
    decided["team1_won"] = (decided["winner"] == decided["team1"]).astype(int)

    # Strictly causal pre-match rolling win rates (updated AFTER each match is recorded)
    team_hist: Dict[str, List[int]] = {}
    t1_form, t2_form = [], []
    for _, row in decided.iterrows():
        t1, t2 = str(row["team1"]), str(row["team2"])
        h1 = team_hist.get(t1, [])
        h2 = team_hist.get(t2, [])
        t1_form.append(round(sum(h1[-10:]) / len(h1[-10:]), 3) if h1 else 0.5)
        t2_form.append(round(sum(h2[-10:]) / len(h2[-10:]), 3) if h2 else 0.5)

        won1 = int(row["winner"] == t1)
        team_hist.setdefault(t1, []).append(won1)
        team_hist.setdefault(t2, []).append(1 - won1)

    decided["t1_recent_form"] = t1_form
    decided["t2_recent_form"] = t2_form
    decided["toss_is_t1"] = (decided["toss_winner"] == decided["team1"]).astype(int)
    return decided


def train_and_compare_match_models(matches_df: pd.DataFrame) -> Dict[str, Any]:
    """Train & compare Logistic Regression, Decision Tree, Random Forest, Gradient Boosting (+ XGBoost if installed)."""
    df = _build_prematch_dataset(matches_df)
    if len(df) < 50:
        return {"error": "Insufficient decided matches for model comparison."}

    cat_cols = ["team1", "team2", "toss_winner", "toss_decision", "venue"]
    num_cols = ["season_year", "t1_recent_form", "t2_recent_form", "toss_is_t1"]
    feat_cols = cat_cols + num_cols

    split_idx = int(len(df) * 0.80)
    train_df, test_df = df.iloc[:split_idx], df.iloc[split_idx:]
    x_train, y_train = train_df[feat_cols], train_df["team1_won"]
    x_test, y_test = test_df[feat_cols], test_df["team1_won"]

    pre = ColumnTransformer(
        transformers=[
            ("cat", OneHotEncoder(handle_unknown="ignore"), cat_cols),
            ("num", StandardScaler(), num_cols),
        ]
    )

    models = {
        "Logistic Regression": LogisticRegression(max_iter=1000, random_state=RANDOM_STATE),
        "Decision Tree": DecisionTreeClassifier(max_depth=5, min_samples_leaf=10, random_state=RANDOM_STATE),
        "Random Forest": RandomForestClassifier(n_estimators=150, max_depth=8, min_samples_leaf=5, random_state=RANDOM_STATE),
        "Gradient Boosting": GradientBoostingClassifier(n_estimators=100, max_depth=3, random_state=RANDOM_STATE),
    }

    try:
        from xgboost import XGBClassifier  # type: ignore
        models["XGBoost"] = XGBClassifier(n_estimators=100, max_depth=3, learning_rate=0.08, eval_metric="logloss", random_state=RANDOM_STATE)
    except ImportError:
        pass

    comparison = []
    best_pipe = None
    best_auc = -1.0
    best_name = ""

    for name, est in models.items():
        pipe = Pipeline([("pre", pre), ("model", est)])
        pipe.fit(x_train, y_train)
        preds = pipe.predict(x_test)
        probs = pipe.predict_proba(x_test)[:, 1]
        auc = float(roc_auc_score(y_test, probs))
        comparison.append(
            {
                "model": name,
                "accuracy": round(float(accuracy_score(y_test, preds)), 4),
                "precision": round(float(precision_score(y_test, preds, zero_division=0)), 4),
                "recall": round(float(recall_score(y_test, preds, zero_division=0)), 4),
                "f1": round(float(f1_score(y_test, preds, zero_division=0)), 4),
                "roc_auc": round(auc, 4),
                "brier_score": round(float(brier_score_loss(y_test, probs)), 4),
            }
        )
        if auc > best_auc:
            best_auc = auc
            best_pipe = pipe
            best_name = name

    baseline_acc = round(float(accuracy_score(y_test, np.full(len(y_test), int(y_train.mode().iloc[0])))), 4)
    return {
        "error": None,
        "comparison": sorted(comparison, key=lambda r: r["roc_auc"], reverse=True),
        "best_model_name": best_name,
        "best_pipeline": best_pipe,
        "baseline_accuracy": baseline_acc,
        "train_size": len(train_df),
        "test_size": len(test_df),
        "disclaimer": "Probabilities are statistical estimates from pre-match historical features, not guaranteed outcomes.",
    }


def predict_match_outcome(
    matches_df: pd.DataFrame,
    team1: str,
    team2: str,
    venue: str,
    toss_winner: Optional[str] = None,
    toss_decision: str = "field",
    model_bundle: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Predict pre-match win probabilities and provide H2H + venue context."""
    bundle = model_bundle or train_and_compare_match_models(matches_df)
    if bundle.get("error"):
        return {"error": bundle["error"]}

    decided = matches_df[~matches_df["is_no_result"]].sort_values(["date", "match_id"])
    h2h = decided[((decided["team1"] == team1) & (decided["team2"] == team2)) | ((decided["team1"] == team2) & (decided["team2"] == team1))]
    t1_wins = int((h2h["winner"] == team1).sum())
    t2_wins = int((h2h["winner"] == team2).sum())

    t1_recent = decided[(decided["team1"] == team1) | (decided["team2"] == team1)].tail(10)
    t2_recent = decided[(decided["team1"] == team2) | (decided["team2"] == team2)].tail(10)
    t1_form = float((t1_recent["winner"] == team1).mean()) if not t1_recent.empty else 0.5
    t2_form = float((t2_recent["winner"] == team2).mean()) if not t2_recent.empty else 0.5

    tw = toss_winner or team1
    row_df = pd.DataFrame(
        [
            {
                "team1": team1,
                "team2": team2,
                "toss_winner": tw,
                "toss_decision": toss_decision,
                "venue": venue,
                "season_year": int(matches_df["season_year"].max()),
                "t1_recent_form": round(t1_form, 3),
                "t2_recent_form": round(t2_form, 3),
                "toss_is_t1": int(tw == team1),
            }
        ]
    )
    prob_t1 = float(bundle["best_pipeline"].predict_proba(row_df)[0][1])
    prob_t2 = 1.0 - prob_t1

    venue_h2h = h2h[h2h["venue"] == venue]
    return {
        "team1": team1,
        "team2": team2,
        "team1_win_prob": round(prob_t1 * 100.0, 1),
        "team2_win_prob": round(prob_t2 * 100.0, 1),
        "predicted_winner": team1 if prob_t1 >= prob_t2 else team2,
        "model_used": bundle["best_model_name"],
        "h2h": {
            "total": int(len(h2h)),
            "team1_wins": t1_wins,
            "team2_wins": t2_wins,
            "venue_matches": int(len(venue_h2h)),
            "venue_team1_wins": int((venue_h2h["winner"] == team1).sum()),
            "venue_team2_wins": int((venue_h2h["winner"] == team2).sum()),
        },
        "recent_form": {"team1_last10_win_pct": round(t1_form * 100.0, 1), "team2_last10_win_pct": round(t2_form * 100.0, 1)},
        "disclaimer": bundle["disclaimer"],
    }


# ---------------------------------------------------------------------------
# Module 3: Auction Intelligence, Undervalued Detection & Squad Simulator
# ---------------------------------------------------------------------------
def get_auction_player_pool(wrangled_df: pd.DataFrame, top_n: int = 100) -> Dict[str, Any]:
    """Compute statistical valuation ratings, undervalued gems, and role recommendations."""
    bat = compute_batting_stats(wrangled_df)
    bowl = compute_bowling_stats(wrangled_df)
    merged = bat[["batter", "matches", "runs", "average", "strike_rate", "boundary_pct"]].merge(
        bowl[["bowler", "wickets", "economy", "overs", "dot_ball_pct"]],
        left_on="batter",
        right_on="bowler",
        how="outer",
    )
    merged["player"] = merged["batter"].fillna(merged["bowler"])
    merged[["matches", "runs", "strike_rate", "boundary_pct", "wickets", "overs", "dot_ball_pct"]] = merged[
        ["matches", "runs", "strike_rate", "boundary_pct", "wickets", "overs", "dot_ball_pct"]
    ].fillna(0)

    merged["role"] = np.where(
        (merged["runs"] >= 500) & (merged["wickets"] >= 25),
        "All-Rounder",
        np.where(merged["wickets"] >= 30, "Bowler", "Batter"),
    )

    # Composite performance rating (0-100) purely from historical data
    raw_score = (merged["runs"] * 0.012) + (merged["wickets"] * 0.55) + (merged["strike_rate"] * 0.14) - (merged["economy"].fillna(8.5) * 0.8)
    max_s = max(float(raw_score.max()), 1.0)
    merged["performance_rating"] = np.clip(np.round((raw_score / max_s) * 100.0, 1), 10.0, 99.5)

    # Estimated value range (analytical estimate, NOT fabricated actual auction prices)
    est_mid = np.round(0.5 + (merged["performance_rating"] / 100.0) * 14.0, 1)
    merged["est_value_min_cr"] = np.round((est_mid * 0.85).clip(lower=0.3), 1)
    merged["est_value_max_cr"] = np.round((est_mid * 1.15), 1)
    merged["est_value_range"] = merged["est_value_min_cr"].astype(str) + "–" + merged["est_value_max_cr"].astype(str) + " Cr"

    # Undervalued: high efficiency (SR>=135 or Econ<=7.5) with moderate volume (under-hyped)
    merged["efficiency_score"] = np.round(
        np.where(
            merged["role"] == "Bowler",
            np.maximum(0, (9.5 - merged["economy"].fillna(9.5)) * 12.0 + merged["dot_ball_pct"] * 0.8),
            (merged["strike_rate"] * 0.45) + (merged["boundary_pct"] * 0.35),
        ),
        1,
    )
    merged["is_undervalued"] = (
        ((merged["strike_rate"] >= 135) & (merged["runs"].between(250, 1800)))
        | ((merged["economy"].notna()) & (merged["economy"] <= 7.6) & (merged["wickets"].between(15, 75)))
    )
    merged["undervalued_reason"] = np.where(
        merged["is_undervalued"],
        np.where(
            merged["role"] == "Bowler",
            "Low economy (" + merged["economy"].round(2).astype(str) + ") with moderate wicket volume (" + merged["wickets"].astype(int).astype(str) + ")",
            "High strike rate (" + merged["strike_rate"].round(1).astype(str) + ") with moderate run volume (" + merged["runs"].astype(int).astype(str) + ")",
        ),
        "Standard market tier",
    )

    pool = merged.sort_values("performance_rating", ascending=False).head(top_n).reset_index(drop=True)
    undervalued = merged[merged["is_undervalued"]].sort_values("efficiency_score", ascending=False).head(30).reset_index(drop=True)

    cols = [
        "player",
        "role",
        "runs",
        "strike_rate",
        "wickets",
        "economy",
        "performance_rating",
        "efficiency_score",
        "est_value_min_cr",
        "est_value_max_cr",
        "est_value_range",
        "undervalued_reason",
    ]
    pool_out = pool[cols].astype(object).where(pd.notnull(pool[cols]), None)
    under_out = undervalued[cols].astype(object).where(pd.notnull(undervalued[cols]), None)
    return {
        "pool": pool_out.to_dict(orient="records"),
        "undervalued": under_out.to_dict(orient="records"),
        "best_by_role": {
            "Best Batter": pool_out[pool_out["role"] == "Batter"].head(3).to_dict(orient="records"),
            "Best All-Rounder": pool_out[pool_out["role"] == "All-Rounder"].head(3).to_dict(orient="records"),
            "Best Bowler": pool_out[pool_out["role"] == "Bowler"].head(3).to_dict(orient="records"),
        },
        "disclaimer": "Valuations are statistical estimates derived from IPL career metrics, not actual auction prices.",
    }


# ---------------------------------------------------------------------------
# Module 4: Live Match Win Probability (Manual / Simulation / API Adapter)
# ---------------------------------------------------------------------------
def compute_live_win_probability(
    target: int,
    current_score: int,
    wickets_lost: int,
    balls_bowled: int,
    total_balls: int = 120,
) -> Dict[str, Any]:
    """Compute live chase win probability, CRR, RRR, and projected score."""
    balls_rem = max(total_balls - balls_bowled, 0)
    runs_req = max(target - current_score, 0)
    wickets_rem = max(10 - wickets_lost, 0)

    crr = round((current_score / balls_bowled) * 6.0, 2) if balls_bowled > 0 else 0.0
    rrr = round((runs_req / balls_rem) * 6.0, 2) if balls_rem > 0 else (0.0 if runs_req == 0 else 99.9)
    projected = round(crr * (total_balls / 6.0)) if balls_bowled > 0 else 0

    if runs_req == 0:
        chase_prob = 100.0
    elif balls_rem == 0 or wickets_rem == 0:
        chase_prob = 0.0
    else:
        # Logistic resource model combining RRR pressure and wickets in hand
        z = (crr - rrr) * 0.45 + (wickets_rem - 4) * 0.35 + (balls_rem / 120.0) * 0.4
        chase_prob = round((1.0 / (1.0 + math.exp(-z))) * 100.0, 1)

    return {
        "mode": "MANUAL / SIMULATION MODE (No live external API key configured)",
        "target": target,
        "current_score": current_score,
        "wickets_lost": wickets_lost,
        "overs_bowled": f"{balls_bowled // 6}.{balls_bowled % 6}",
        "runs_required": runs_req,
        "balls_remaining": balls_rem,
        "crr": crr,
        "rrr": rrr,
        "projected_score": projected,
        "chasing_win_prob": chase_prob,
        "defending_win_prob": round(100.0 - chase_prob, 1),
    }


# ---------------------------------------------------------------------------
# Module 5: Commentator Intelligence Assistant
# ---------------------------------------------------------------------------
def generate_commentator_brief(
    matches_df: pd.DataFrame,
    wrangled_df: pd.DataFrame,
    batter: str,
    bowler: str,
    venue: str,
) -> Dict[str, Any]:
    """Generate strictly data-verified commentary insights for a live matchup."""
    matchup = compute_batter_vs_bowler(wrangled_df, batter, bowler)
    reg = wrangled_df[wrangled_df["is_super_over"] == 0]

    bat_v = reg[(reg["batter"] == batter) & (reg["venue"] == venue)]
    bat_v_runs = int(bat_v["batsman_runs"].sum())
    bat_v_matches = int(bat_v["match_id"].nunique())

    death_b = reg[(reg["bowler"] == bowler) & (reg["match_phase"] == "Death")]
    d_balls = int(death_b["is_legal_delivery"].sum())
    d_econ = round(float(death_b["bowler_runs"].sum()) / (d_balls / 6.0), 2) if d_balls > 0 else None

    insights = [
        f"{batter} vs {bowler}: {matchup['runs']} runs off {matchup['balls']} balls (SR {matchup['strike_rate']}, {matchup['dismissals']} dismissal(s)).",
        f"At {venue}, {batter} has scored {bat_v_runs:,} runs across {bat_v_matches} IPL match(es).",
    ]
    if d_econ is not None:
        insights.append(f"In Death overs (16–20), {bowler} has a career economy of {d_econ:.2f} RPO across {d_balls // 6} overs.")

    return {"matchup": matchup, "insights": insights}


# ---------------------------------------------------------------------------
# Module 6: Playing XI Optimizer
# ---------------------------------------------------------------------------
def optimize_playing_xi(wrangled_df: pd.DataFrame, team_name: Optional[str] = None) -> Dict[str, Any]:
    """Recommend a balanced 11-player XI (5 Batters, 2 All-Rounders, 4 Bowlers) from real stats."""
    pool_data = get_auction_player_pool(wrangled_df, top_n=120)["pool"]
    if team_name:
        reg = wrangled_df[(wrangled_df["is_super_over"] == 0) & ((wrangled_df["batting_team"] == team_name) | (wrangled_df["bowling_team"] == team_name))]
        team_players = set(reg["batter"].unique()) | set(reg["bowler"].unique())
        filtered = [p for p in pool_data if p["player"] in team_players]
        if len(filtered) >= 11:
            pool_data = filtered

    batters = [p for p in pool_data if p["role"] == "Batter"][:5]
    all_rounders = [p for p in pool_data if p["role"] == "All-Rounder"][:2]
    bowlers = [p for p in pool_data if p["role"] == "Bowler"][:4]
    xi = batters + all_rounders + bowlers

    if len(xi) < 11:
        chosen = {p["player"] for p in xi}
        for p in pool_data:
            if p["player"] not in chosen:
                xi.append(p)
                chosen.add(p["player"])
            if len(xi) == 11:
                break

    return {
        "team_context": team_name or "All-IPL Best XI",
        "playing_xi": xi[:11],
        "composition": {
            "batters": sum(1 for p in xi[:11] if p["role"] == "Batter"),
            "all_rounders": sum(1 for p in xi[:11] if p["role"] == "All-Rounder"),
            "bowlers": sum(1 for p in xi[:11] if p["role"] == "Bowler"),
        },
    }


# ---------------------------------------------------------------------------
# Module 7: Player Performance Forecasting (Time-Aware Ridge Regression)
# ---------------------------------------------------------------------------
def forecast_player_performance(wrangled_df: pd.DataFrame, player_name: str) -> Dict[str, Any]:
    """Forecast next-match & next-5-match runs/wickets using time-aware Ridge regression."""
    reg = wrangled_df[wrangled_df["is_super_over"] == 0]
    bat_s = (
        reg[reg["batter"] == player_name]
        .groupby(["season_year", "match_id"], as_index=False)["batsman_runs"]
        .sum()
        .sort_values(["season_year", "match_id"])
        .reset_index(drop=True)
    )
    if len(bat_s) < 6:
        return {"player": player_name, "error": "Insufficient match history (< 6 innings) for forecasting."}

    bat_s["seq"] = np.arange(len(bat_s))
    x = bat_s[["seq"]].values
    y = bat_s["batsman_runs"].values

    split = int(len(bat_s) * 0.8)
    model = Ridge(alpha=1.0)
    model.fit(x[:split], y[:split])
    test_preds = model.predict(x[split:])
    mae = float(np.mean(np.abs(y[split:] - test_preds))) if len(test_preds) else float(np.std(y))

    model.fit(x, y)
    next_1 = max(0.0, float(model.predict([[len(bat_s)]])[0]))
    next_5 = max(0.0, float(sum(max(0.0, float(model.predict([[len(bat_s) + i]])[0])) for i in range(5))))

    return {
        "player": player_name,
        "innings_analyzed": len(bat_s),
        "career_avg_per_innings": round(float(np.mean(y)), 1),
        "expected_next_match_runs": round(next_1, 1),
        "expected_next_5_matches_runs": round(next_5, 1),
        "uncertainty_mae": round(mae, 1),
        "uncertainty_note": f"Time-aware Ridge regression MAE is ±{mae:.1f} runs/innings; cricket innings have high natural variance.",
        "error": None,
    }
