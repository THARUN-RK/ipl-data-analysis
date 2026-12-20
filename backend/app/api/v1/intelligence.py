"""FastAPI v1 Intelligence endpoints (Match Prediction, Matchups, Auction, Live, XI, Forecast)."""

from __future__ import annotations

from functools import lru_cache
import sys
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, Query

from app.api.deps import get_current_user
from app.core.config import PROJECT_ROOT
from app.models.auth import User

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.data_cleaning import run_cleaning_pipeline
from src.data_wrangling import wrangle_ipl_data
from src.intelligence_engine import (
    compute_batter_vs_bowler,
    compute_live_win_probability,
    forecast_player_performance,
    generate_commentator_brief,
    get_auction_player_pool,
    optimize_playing_xi,
    predict_match_outcome,
    train_and_compare_match_models,
)

router = APIRouter(prefix="/intelligence", tags=["Franchise Intelligence"])


@lru_cache(maxsize=1)
def _get_ipl_frames() -> tuple[Any, Any, Dict[str, Any]]:
    mc, dc, _ = run_cleaning_pipeline(save_outputs=False)
    m_df, w_df = wrangle_ipl_data(mc, dc, save_output=False)
    bundle = train_and_compare_match_models(m_df)
    return m_df, w_df, bundle


@router.get("/match-models")
def match_models(_: User = Depends(get_current_user)) -> dict:
    _, _, bundle = _get_ipl_frames()
    return {k: v for k, v in bundle.items() if k != "best_pipeline"}


@router.get("/predict-match")
def predict_match(
    team1: str = Query(default="Mumbai Indians"),
    team2: str = Query(default="Chennai Super Kings"),
    venue: str = Query(default="Wankhede Stadium"),
    toss_winner: Optional[str] = None,
    toss_decision: str = Query(default="field"),
    _: User = Depends(get_current_user),
) -> dict:
    m_df, _, bundle = _get_ipl_frames()
    return predict_match_outcome(m_df, team1, team2, venue, toss_winner, toss_decision, bundle)


@router.get("/batter-vs-bowler")
def batter_vs_bowler(
    batter: str = Query(default="V Kohli"),
    bowler: str = Query(default="JJ Bumrah"),
    _: User = Depends(get_current_user),
) -> dict:
    _, w_df, _ = _get_ipl_frames()
    return compute_batter_vs_bowler(w_df, batter, bowler)


@router.get("/auction-pool")
def auction_pool(_: User = Depends(get_current_user)) -> dict:
    _, w_df, _ = _get_ipl_frames()
    return get_auction_player_pool(w_df, top_n=80)


@router.get("/live-win-prob")
def live_win_prob(
    target: int = Query(default=185, ge=1),
    current_score: int = Query(default=110, ge=0),
    wickets_lost: int = Query(default=3, ge=0, le=10),
    balls_bowled: int = Query(default=78, ge=0, le=120),
    _: User = Depends(get_current_user),
) -> dict:
    return compute_live_win_probability(target, current_score, wickets_lost, balls_bowled)


@router.get("/commentator-brief")
def commentator_brief(
    batter: str = Query(default="V Kohli"),
    bowler: str = Query(default="JJ Bumrah"),
    venue: str = Query(default="M. Chinnaswamy Stadium"),
    _: User = Depends(get_current_user),
) -> dict:
    m_df, w_df, _ = _get_ipl_frames()
    return generate_commentator_brief(m_df, w_df, batter, bowler, venue)


@router.get("/playing-xi")
def playing_xi(
    team: Optional[str] = None,
    _: User = Depends(get_current_user),
) -> dict:
    _, w_df, _ = _get_ipl_frames()
    return optimize_playing_xi(w_df, team)


@router.get("/forecast")
def player_forecast(
    player: str = Query(default="V Kohli"),
    _: User = Depends(get_current_user),
) -> dict:
    _, w_df, _ = _get_ipl_frames()
    return forecast_player_performance(w_df, player)
