"""Analytics endpoints backed by imported PostgreSQL/SQLite tables & existing ML pipeline."""

from __future__ import annotations

import sys
from pathlib import Path

from fastapi import APIRouter, Depends
from sqlalchemy import desc, func
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import PROJECT_ROOT
from app.database.session import get_db
from app.models.auth import User
from app.models.ipl import Match, Player, PlayerStatistic, Team

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

router = APIRouter(prefix="/analytics", tags=["Cricket Analytics"])


@router.get("/overview")
def analytics_overview(
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> dict:
    """Return real database KPIs for the SaaS dashboard."""
    total_players = db.query(func.count(Player.id)).scalar() or 0
    total_matches = db.query(func.count(Match.id)).scalar() or 0
    total_teams = db.query(func.count(Team.id)).scalar() or 0
    total_seasons = db.query(func.count(func.distinct(Match.season_year))).scalar() or 0
    total_stats = db.query(func.count(PlayerStatistic.id)).scalar() or 0

    top_bat = (
        db.query(Player.name, PlayerStatistic.runs, PlayerStatistic.strike_rate, PlayerStatistic.batting_average)
        .join(PlayerStatistic, Player.id == PlayerStatistic.player_id)
        .order_by(desc(PlayerStatistic.runs))
        .limit(10)
        .all()
    )
    top_bowl = (
        db.query(Player.name, PlayerStatistic.wickets, PlayerStatistic.economy, PlayerStatistic.best_figures)
        .join(PlayerStatistic, Player.id == PlayerStatistic.player_id)
        .order_by(desc(PlayerStatistic.wickets))
        .limit(10)
        .all()
    )
    season_matches = (
        db.query(Match.season_year, func.count(Match.id))
        .group_by(Match.season_year)
        .order_by(Match.season_year.asc())
        .all()
    )

    return {
        "kpis": {
            "total_players": total_players,
            "total_matches": total_matches,
            "total_teams": total_teams,
            "total_seasons": total_seasons,
            "available_player_statistics": total_stats,
        },
        "top_batsmen": [{"name": n, "runs": r, "strike_rate": sr, "average": avg} for n, r, sr, avg in top_bat],
        "top_bowlers": [{"name": n, "wickets": w, "economy": e, "best_figures": bf} for n, w, e, bf in top_bowl],
        "season_matches": [{"season_year": s, "matches": c} for s, c in season_matches],
    }
