"""Player Intelligence REST APIs: listing, search, compare, statistics, seasons."""

from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import asc, desc
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.database.session import get_db
from app.models.auth import User
from app.models.ipl import Player, PlayerSeason, PlayerStatistic
from app.schemas.player import PaginatedPlayersResponse, PlayerListItem, PlayerSeasonOut, PlayerStatisticOut

router = APIRouter(prefix="/players", tags=["Player Intelligence"])


def _to_item(p: Player, st: PlayerStatistic | None) -> PlayerListItem:
    return PlayerListItem(
        id=p.id,
        player_slug=p.player_slug,
        name=p.name,
        full_name=p.full_name,
        country=p.country,
        playing_role=p.playing_role,
        batting_style=p.batting_style,
        bowling_style=p.bowling_style,
        primary_team=p.primary_team,
        stats=PlayerStatisticOut.model_validate(st) if st else None,
    )


@router.get("/search", response_model=List[PlayerListItem])
def search_players(
    q: str = Query(min_length=1, max_length=100),
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> List[PlayerListItem]:
    """Fast autocomplete search across player names."""
    rows = (
        db.query(Player, PlayerStatistic)
        .outerjoin(PlayerStatistic, Player.id == PlayerStatistic.player_id)
        .filter(Player.name.ilike(f"%{q.strip()}%"))
        .order_by(desc(PlayerStatistic.runs))
        .limit(limit)
        .all()
    )
    return [_to_item(p, st) for p, st in rows]


@router.get("/compare")
def compare_players(
    player_a_id: int = Query(..., ge=1),
    player_b_id: int = Query(..., ge=1),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> dict:
    """Compare two players side-by-side using real database statistics."""
    pa = db.get(Player, player_a_id)
    pb = db.get(Player, player_b_id)
    if pa is None or pb is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="One or both players not found")
    sa = db.query(PlayerStatistic).filter(PlayerStatistic.player_id == pa.id).first()
    sb = db.query(PlayerStatistic).filter(PlayerStatistic.player_id == pb.id).first()
    return {"player_a": _to_item(pa, sa), "player_b": _to_item(pb, sb)}


@router.get("", response_model=PaginatedPlayersResponse)
def list_players(
    name: Optional[str] = None,
    country: Optional[str] = None,
    playing_role: Optional[str] = None,
    batting_style: Optional[str] = None,
    bowling_style: Optional[str] = None,
    team: Optional[str] = None,
    season: Optional[int] = None,
    min_runs: Optional[int] = Query(default=None, ge=0),
    min_wickets: Optional[int] = Query(default=None, ge=0),
    min_strike_rate: Optional[float] = Query(default=None, ge=0.0),
    max_economy: Optional[float] = Query(default=None, ge=0.0),
    min_average: Optional[float] = Query(default=None, ge=0.0),
    sort_by: str = Query(default="runs", pattern="^(runs|wickets|strike_rate|batting_average|economy|name)$"),
    sort_dir: str = Query(default="desc", pattern="^(asc|desc)$"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> PaginatedPlayersResponse:
    """Paginated, filterable, sortable player intelligence query."""
    query = db.query(Player, PlayerStatistic).outerjoin(PlayerStatistic, Player.id == PlayerStatistic.player_id)

    if name:
        query = query.filter(Player.name.ilike(f"%{name.strip()}%"))
    if country:
        query = query.filter(Player.country.ilike(f"%{country.strip()}%"))
    if playing_role:
        query = query.filter(Player.playing_role.ilike(f"%{playing_role.strip()}%"))
    if batting_style:
        query = query.filter(Player.batting_style.ilike(f"%{batting_style.strip()}%"))
    if bowling_style:
        query = query.filter(Player.bowling_style.ilike(f"%{bowling_style.strip()}%"))
    if team:
        query = query.filter(Player.primary_team.ilike(f"%{team.strip()}%"))
    if season is not None:
        sub = db.query(PlayerSeason.player_id).filter(PlayerSeason.season_year == season)
        query = query.filter(Player.id.in_(sub))
    if min_runs is not None:
        query = query.filter(PlayerStatistic.runs >= min_runs)
    if min_wickets is not None:
        query = query.filter(PlayerStatistic.wickets >= min_wickets)
    if min_strike_rate is not None:
        query = query.filter(PlayerStatistic.strike_rate >= min_strike_rate)
    if max_economy is not None:
        query = query.filter(PlayerStatistic.economy.is_not(None), PlayerStatistic.economy <= max_economy)
    if min_average is not None:
        query = query.filter(PlayerStatistic.batting_average.is_not(None), PlayerStatistic.batting_average >= min_average)

    sort_map = {
        "runs": PlayerStatistic.runs,
        "wickets": PlayerStatistic.wickets,
        "strike_rate": PlayerStatistic.strike_rate,
        "batting_average": PlayerStatistic.batting_average,
        "economy": PlayerStatistic.economy,
        "name": Player.name,
    }
    sort_col = sort_map[sort_by]
    query = query.order_by(asc(sort_col) if sort_dir == "asc" else desc(sort_col))

    total = query.count()
    rows = query.offset((page - 1) * page_size).limit(page_size).all()
    return PaginatedPlayersResponse(
        total=total,
        page=page,
        page_size=page_size,
        items=[_to_item(p, st) for p, st in rows],
    )


@router.get("/{player_id}", response_model=PlayerListItem)
def get_player(
    player_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> PlayerListItem:
    """Get a single player profile + statistics."""
    p = db.get(Player, player_id)
    if p is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Player not found")
    st = db.query(PlayerStatistic).filter(PlayerStatistic.player_id == p.id).first()
    return _to_item(p, st)


@router.get("/{player_id}/statistics", response_model=PlayerStatisticOut)
def get_player_statistics(
    player_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> PlayerStatistic:
    """Get career statistics for a player."""
    st = db.query(PlayerStatistic).filter(PlayerStatistic.player_id == player_id).first()
    if st is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Player statistics not found")
    return st


@router.get("/{player_id}/seasons", response_model=List[PlayerSeasonOut])
def get_player_seasons(
    player_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> List[PlayerSeason]:
    """Get season-by-season breakdown for a player."""
    p = db.get(Player, player_id)
    if p is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Player not found")
    return (
        db.query(PlayerSeason)
        .filter(PlayerSeason.player_id == player_id)
        .order_by(PlayerSeason.season_year.asc())
        .all()
    )
