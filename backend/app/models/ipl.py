"""IPL Cricket Domain ORM models: venues, teams, players, stats, seasons, images, matches, deliveries."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.database.session import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Venue(Base):
    __tablename__ = "venues"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(200), unique=True, nullable=False, index=True)
    city: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)


class Team(Base):
    __tablename__ = "teams"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(150), unique=True, nullable=False, index=True)
    short_code: Mapped[Optional[str]] = mapped_column(String(16), nullable=True)


class Player(Base):
    __tablename__ = "players"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    player_slug: Mapped[str] = mapped_column(String(150), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False, index=True)
    full_name: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    country: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    playing_role: Mapped[Optional[str]] = mapped_column(String(60), nullable=True)
    batting_style: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    bowling_style: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    primary_team: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class PlayerImage(Base):
    __tablename__ = "player_images"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    player_id: Mapped[int] = mapped_column(ForeignKey("players.id", ondelete="CASCADE"), unique=True, nullable=False)
    image_url: Mapped[str] = mapped_column(String(500), nullable=False)


class PlayerStatistic(Base):
    __tablename__ = "player_statistics"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    player_id: Mapped[int] = mapped_column(ForeignKey("players.id", ondelete="CASCADE"), unique=True, nullable=False, index=True)
    matches: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    innings: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    runs: Mapped[int] = mapped_column(Integer, default=0, nullable=False, index=True)
    balls_faced: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    dismissals: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    highest_score: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    batting_average: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    strike_rate: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    fours: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    sixes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    fifties: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    hundreds: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    boundary_pct: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    wickets: Mapped[int] = mapped_column(Integer, default=0, nullable=False, index=True)
    overs_bowled: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    runs_conceded: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    economy: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    bowling_average: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    dot_ball_pct: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    best_figures: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)


class PlayerSeason(Base):
    __tablename__ = "player_seasons"
    __table_args__ = (UniqueConstraint("player_id", "season_year", name="uq_player_season"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    player_id: Mapped[int] = mapped_column(ForeignKey("players.id", ondelete="CASCADE"), nullable=False, index=True)
    season_year: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    team_name: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    runs: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    balls_faced: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    wickets: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    runs_conceded: Mapped[int] = mapped_column(Integer, default=0, nullable=False)


class Match(Base):
    __tablename__ = "matches"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    match_id: Mapped[int] = mapped_column(Integer, unique=True, nullable=False, index=True)
    season_year: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    match_date: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    venue: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    city: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    team1: Mapped[str] = mapped_column(String(150), nullable=False, index=True)
    team2: Mapped[str] = mapped_column(String(150), nullable=False, index=True)
    toss_winner: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    toss_decision: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    winner: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    result: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    result_margin: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    player_of_match: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    is_dls: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_no_result: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


class Delivery(Base):
    __tablename__ = "deliveries"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    match_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    inning: Mapped[int] = mapped_column(Integer, nullable=False)
    over: Mapped[int] = mapped_column(Integer, nullable=False)
    ball: Mapped[int] = mapped_column(Integer, nullable=False)
    batting_team: Mapped[str] = mapped_column(String(150), nullable=False)
    bowling_team: Mapped[str] = mapped_column(String(150), nullable=False)
    batter: Mapped[str] = mapped_column(String(150), nullable=False, index=True)
    bowler: Mapped[str] = mapped_column(String(150), nullable=False, index=True)
    batsman_runs: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    extra_runs: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_runs: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_wicket: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    dismissal_kind: Mapped[Optional[str]] = mapped_column(String(60), nullable=True)
