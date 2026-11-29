"""Idempotent IPL dataset importer reusing existing src/ cleaning & wrangling pipeline."""

from __future__ import annotations

import logging
import re
import sys
from pathlib import Path
from typing import Any, Dict

import pandas as pd

BACKEND_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = BACKEND_DIR.parent
for p in (str(BACKEND_DIR), str(PROJECT_ROOT)):
    if p not in sys.path:
        sys.path.insert(0, p)

from app.core.permissions import PermissionCode, RoleName
from app.database.session import Base, SessionLocal, engine
from app.models.ipl import Match, Player, PlayerSeason, PlayerStatistic, Team, Venue
from app.models.saas import Permission, Role
from src.config import PLAYERS_DATA_PATH
from src.data_cleaning import DatasetValidationError, run_cleaning_pipeline
from src.data_mining import compute_batting_stats, compute_bowling_stats
from src.data_wrangling import wrangle_ipl_data

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
logger = logging.getLogger("ipl_importer")


def _slugify_player(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.strip().lower()).strip("-") or "player"


def seed_rbac_tables(db) -> None:
    """Seed canonical Role and Permission rows idempotently."""
    for role in RoleName:
        if not db.query(Role).filter(Role.name == role.value).first():
            db.add(Role(name=role.value, description=f"{role.value} RBAC role"))
    for perm in PermissionCode:
        if not db.query(Permission).filter(Permission.code == perm.value).first():
            db.add(Permission(code=perm.value, description=f"Permission {perm.value}"))
    db.commit()


def run_import() -> Dict[str, Any]:
    """Validate, clean, wrangle, and import IPL data into the SaaS database."""
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    report: Dict[str, Any] = {"venues": 0, "teams": 0, "matches": 0, "players": 0, "seasons": 0, "failed": 0}

    try:
        seed_rbac_tables(db)
        matches_clean, deliveries_clean, _ = run_cleaning_pipeline(save_outputs=False)
        matches_df, wrangled_df = wrangle_ipl_data(matches_clean, deliveries_clean, save_output=False)

        # 1. Venues
        existing_venues = {v.name for v in db.query(Venue.name).all()}
        for venue_name, city_grp in matches_df.groupby("venue")["city"].first().items():
            v_str = str(venue_name)
            if v_str not in existing_venues:
                db.add(Venue(name=v_str, city=str(city_grp) if pd.notna(city_grp) else None))
                existing_venues.add(v_str)
                report["venues"] += 1

        # 2. Teams
        existing_teams = {t.name for t in db.query(Team.name).all()}
        all_teams = sorted(pd.unique(pd.concat([matches_df["team1"], matches_df["team2"]])).tolist())
        for t_name in all_teams:
            if t_name not in existing_teams:
                short = "".join(w[0] for w in str(t_name).split()[:3]).upper()
                db.add(Team(name=str(t_name), short_code=short))
                existing_teams.add(str(t_name))
                report["teams"] += 1

        # 3. Matches (prevent duplicate imports by match_id)
        existing_match_ids = {m[0] for m in db.query(Match.match_id).all()}
        for _, r in matches_df.iterrows():
            mid = int(r["match_id"])
            if mid in existing_match_ids:
                continue
            db.add(
                Match(
                    match_id=mid,
                    season_year=int(r["season_year"]),
                    match_date=r["date"].strftime("%Y-%m-%d") if pd.notna(r["date"]) else None,
                    venue=str(r["venue"]),
                    city=str(r["city"]) if pd.notna(r.get("city")) else None,
                    team1=str(r["team1"]),
                    team2=str(r["team2"]),
                    toss_winner=str(r["toss_winner"]) if pd.notna(r.get("toss_winner")) else None,
                    toss_decision=str(r["toss_decision"]) if pd.notna(r.get("toss_decision")) else None,
                    winner=str(r["winner"]) if pd.notna(r.get("winner")) else None,
                    result=str(r["result"]) if pd.notna(r.get("result")) else None,
                    result_margin=float(r.get("result_margin", 0.0) or 0.0),
                    player_of_match=str(r["player_of_match"]) if pd.notna(r.get("player_of_match")) else None,
                    is_dls=bool(r.get("is_dls", False)),
                    is_no_result=bool(r.get("is_no_result", False)),
                )
            )
            existing_match_ids.add(mid)
            report["matches"] += 1
        db.commit()

        # 4. Players + Statistics
        bat_stats = compute_batting_stats(wrangled_df)
        bowl_stats = compute_bowling_stats(wrangled_df)
        bat_map = bat_stats.set_index("batter").to_dict(orient="index") if not bat_stats.empty else {}
        bowl_map = bowl_stats.set_index("bowler").to_dict(orient="index") if not bowl_stats.empty else {}

        # Optional player metadata lookup
        meta_map: Dict[str, dict] = {}
        if PLAYERS_DATA_PATH.exists():
            pm_df = pd.read_csv(PLAYERS_DATA_PATH)
            for _, pr in pm_df.iterrows():
                meta_map[str(pr["player_name"]).strip()] = {
                    "full_name": str(pr["player_full_name"]) if pd.notna(pr.get("player_full_name")) else None,
                    "batting_style": str(pr["bat_style"]) if pd.notna(pr.get("bat_style")) else None,
                    "bowling_style": str(pr["bowl_style"]) if pd.notna(pr.get("bowl_style")) else None,
                    "playing_role": str(pr["field_pos"]) if pd.notna(pr.get("field_pos")) else None,
                }

        reg = wrangled_df[wrangled_df["is_super_over"] == 0]
        primary_team_bat = reg.groupby("batter")["batting_team"].agg(lambda s: s.mode().iloc[0] if not s.empty else None).to_dict()
        primary_team_bowl = reg.groupby("bowler")["bowling_team"].agg(lambda s: s.mode().iloc[0] if not s.empty else None).to_dict()

        all_players = sorted(set(bat_map.keys()) | set(bowl_map.keys()))
        slug_to_player = {p.player_slug: p for p in db.query(Player).all()}

        for name in all_players:
            slug = _slugify_player(name)
            p_meta = meta_map.get(name, {})
            p_team = primary_team_bat.get(name) or primary_team_bowl.get(name)

            if slug not in slug_to_player:
                p_obj = Player(
                    player_slug=slug,
                    name=name,
                    full_name=p_meta.get("full_name"),
                    batting_style=p_meta.get("batting_style"),
                    bowling_style=p_meta.get("bowling_style"),
                    playing_role=p_meta.get("playing_role"),
                    primary_team=str(p_team) if p_team else None,
                )
                db.add(p_obj)
                db.flush()
                slug_to_player[slug] = p_obj
                report["players"] += 1
            else:
                p_obj = slug_to_player[slug]

            b = bat_map.get(name, {})
            w = bowl_map.get(name, {})
            existing_st = db.query(PlayerStatistic).filter(PlayerStatistic.player_id == p_obj.id).first()
            if existing_st is None:
                db.add(
                    PlayerStatistic(
                        player_id=p_obj.id,
                        matches=int(max(b.get("matches", 0), w.get("matches", 0))),
                        innings=int(b.get("innings", 0)),
                        runs=int(b.get("runs", 0)),
                        balls_faced=int(b.get("balls", 0)),
                        dismissals=int(b.get("dismissals", 0)),
                        highest_score=int(b.get("highest_score", 0)),
                        batting_average=None if pd.isna(b.get("average", float("nan"))) else float(b["average"]),
                        strike_rate=float(b.get("strike_rate", 0.0)),
                        fours=int(b.get("fours", 0)),
                        sixes=int(b.get("sixes", 0)),
                        fifties=int(b.get("fifties", 0)),
                        hundreds=int(b.get("hundreds", 0)),
                        boundary_pct=float(b.get("boundary_pct", 0.0)),
                        wickets=int(w.get("wickets", 0)),
                        overs_bowled=float(w.get("overs", 0.0)),
                        runs_conceded=int(w.get("runs_conceded", 0)),
                        economy=None if not w else float(w.get("economy", 0.0)),
                        bowling_average=None if pd.isna(w.get("average", float("nan"))) else float(w["average"]),
                        dot_ball_pct=float(w.get("dot_ball_pct", 0.0)),
                        best_figures=str(w["best_figures"]) if w.get("best_figures") else None,
                    )
                )
        db.commit()

        # 5. Player Seasons
        s_bat = reg.groupby(["batter", "season_year"], as_index=False).agg(
            runs=("batsman_runs", "sum"),
            balls_faced=("is_batter_ball", "sum"),
            team_name=("batting_team", "first"),
        )
        s_bowl = reg.groupby(["bowler", "season_year"], as_index=False).agg(
            wickets=("is_bowler_wicket", "sum"),
            runs_conceded=("bowler_runs", "sum"),
        )
        season_merged = s_bat.merge(
            s_bowl,
            left_on=["batter", "season_year"],
            right_on=["bowler", "season_year"],
            how="outer",
        )
        existing_ps = {(ps.player_id, ps.season_year) for ps in db.query(PlayerSeason.player_id, PlayerSeason.season_year).all()}
        for _, sr in season_merged.iterrows():
            pname = sr["batter"] if pd.notna(sr.get("batter")) else sr.get("bowler")
            if not pname:
                continue
            p_obj = slug_to_player.get(_slugify_player(str(pname)))
            if not p_obj:
                continue
            yr = int(sr["season_year"])
            if (p_obj.id, yr) in existing_ps:
                continue
            db.add(
                PlayerSeason(
                    player_id=p_obj.id,
                    season_year=yr,
                    team_name=str(sr["team_name"]) if pd.notna(sr.get("team_name")) else None,
                    runs=int(sr["runs"]) if pd.notna(sr.get("runs")) else 0,
                    balls_faced=int(sr["balls_faced"]) if pd.notna(sr.get("balls_faced")) else 0,
                    wickets=int(sr["wickets"]) if pd.notna(sr.get("wickets")) else 0,
                    runs_conceded=int(sr["runs_conceded"]) if pd.notna(sr.get("runs_conceded")) else 0,
                )
            )
            existing_ps.add((p_obj.id, yr))
            report["seasons"] += 1
        db.commit()

        logger.info("IPL Import Complete: %s", report)
        return report
    except DatasetValidationError as exc:
        logger.error("Dataset validation failed: %s", exc)
        raise
    finally:
        db.close()


if __name__ == "__main__":
    print("Import report:", run_import())
