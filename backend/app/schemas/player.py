"""Player Intelligence API schemas."""

from __future__ import annotations

from typing import List, Optional

from pydantic import BaseModel, ConfigDict


class PlayerStatisticOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    matches: int
    innings: int
    runs: int
    balls_faced: int
    dismissals: int
    highest_score: int
    batting_average: Optional[float]
    strike_rate: float
    fours: int
    sixes: int
    fifties: int
    hundreds: int
    boundary_pct: float
    wickets: int
    overs_bowled: float
    runs_conceded: int
    economy: Optional[float]
    bowling_average: Optional[float]
    dot_ball_pct: float
    best_figures: Optional[str]


class PlayerSeasonOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    season_year: int
    team_name: Optional[str]
    runs: int
    balls_faced: int
    wickets: int
    runs_conceded: int


class PlayerListItem(BaseModel):
    id: int
    player_slug: str
    name: str
    full_name: Optional[str]
    country: Optional[str]
    playing_role: Optional[str]
    batting_style: Optional[str]
    bowling_style: Optional[str]
    primary_team: Optional[str]
    stats: Optional[PlayerStatisticOut] = None


class PaginatedPlayersResponse(BaseModel):
    total: int
    page: int
    page_size: int
    items: List[PlayerListItem]
