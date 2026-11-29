"""Automated API, RBAC, Player Intelligence, and Cross-Tenant Isolation security tests."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.database.session import Base, get_db
from app.main import app
from app.models.ipl import Match, Player, PlayerSeason, PlayerStatistic, Team

TEST_DB_PATH = BACKEND_DIR / "test_saas.db"
engine = create_engine(f"sqlite:///{TEST_DB_PATH.as_posix()}", connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = override_get_db


@pytest.fixture(scope="module", autouse=True)
def setup_test_db():
    if TEST_DB_PATH.exists():
        TEST_DB_PATH.unlink()
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    # Seed minimal real-structure IPL entities for player & analytics API tests
    p1 = Player(player_slug="v-kohli", name="V Kohli", primary_team="Royal Challengers Bengaluru")
    p2 = Player(player_slug="rg-sharma", name="RG Sharma", primary_team="Mumbai Indians")
    db.add_all([p1, p2])
    db.flush()
    db.add_all([
        PlayerStatistic(player_id=p1.id, matches=250, innings=242, runs=8000, balls_faced=6000, dismissals=200, highest_score=113, batting_average=40.0, strike_rate=133.33, fours=700, sixes=270),
        PlayerStatistic(player_id=p2.id, matches=255, innings=250, runs=6600, balls_faced=5000, dismissals=220, highest_score=109, batting_average=30.0, strike_rate=132.0, fours=600, sixes=280),
        PlayerSeason(player_id=p1.id, season_year=2024, team_name="Royal Challengers Bengaluru", runs=741, balls_faced=479, wickets=0, runs_conceded=0),
    ])
    db.add(Team(name="Mumbai Indians", short_code="MI"))
    db.add(Match(match_id=1001, season_year=2024, venue="Wankhede Stadium", team1="Mumbai Indians", team2="Royal Challengers Bengaluru", winner="Mumbai Indians"))
    db.commit()
    db.close()
    yield
    engine.dispose()
    if TEST_DB_PATH.exists():
        TEST_DB_PATH.unlink()


client = TestClient(app)


def _register_and_login(email: str, name: str, password: str = "StrongPass123!") -> dict[str, str]:
    r = client.post("/api/v1/auth/register", json={"email": email, "full_name": name, "password": password})
    assert r.status_code == 201, r.text
    assert "password_hash" not in r.json()
    login_r = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert login_r.status_code == 200, login_r.text
    tok = login_r.json()
    return {"Authorization": f"Bearer {tok['access_token']}", "refresh": tok["refresh_token"]}


def test_auth_flow_and_invalid_credentials():
    toks = _register_and_login("owner_a@ipl.com", "Owner A")
    headers = {"Authorization": toks["Authorization"]}

    me = client.get("/api/v1/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["email"] == "owner_a@ipl.com"

    bad = client.post("/api/v1/auth/login", json={"email": "owner_a@ipl.com", "password": "WrongPassword"})
    assert bad.status_code == 401

    ref = client.post("/api/v1/auth/refresh", json={"refresh_token": toks["refresh"]})
    assert ref.status_code == 200

    out = client.post("/api/v1/auth/logout", json={"refresh_token": ref.json()["refresh_token"]}, headers=headers)
    assert out.status_code == 200


def test_tenant_isolation_and_rbac_permissions():
    tok_a = _register_and_login("tenant_a@ipl.com", "Owner Alpha")
    tok_b = _register_and_login("tenant_b@ipl.com", "Owner Beta")
    tok_viewer = _register_and_login("viewer_a@ipl.com", "Viewer Alpha")

    h_a = {"Authorization": tok_a["Authorization"]}
    h_b = {"Authorization": tok_b["Authorization"]}
    h_v = {"Authorization": tok_viewer["Authorization"]}

    # Create Franchise A & Franchise B
    fa = client.post("/api/v1/franchises", json={"name": "Alpha Titans", "short_code": "AT"}, headers=h_a)
    fb = client.post("/api/v1/franchises", json={"name": "Beta Kings", "short_code": "BK"}, headers=h_b)
    assert fa.status_code == 201 and fb.status_code == 201
    fa_id, fb_id = fa.json()["id"], fb.json()["id"]

    # Owner B creates a private scouting report in Franchise B
    rep = client.post(
        f"/api/v1/franchises/{fb_id}/scouting",
        json={"player_id": 1, "rating": 9.2, "summary": "Top-order anchor target", "target_price_cr": 14.0},
        headers=h_b,
    )
    assert rep.status_code == 201

    # CRITICAL SECURITY TEST: User A must NOT access Franchise B's private records (HTTP 403)
    assert client.get(f"/api/v1/franchises/{fb_id}", headers=h_a).status_code == 403
    assert client.get(f"/api/v1/franchises/{fb_id}/members", headers=h_a).status_code == 403
    assert client.get(f"/api/v1/franchises/{fb_id}/scouting", headers=h_a).status_code == 403
    assert client.post(
        f"/api/v1/franchises/{fb_id}/scouting",
        json={"player_id": 1, "rating": 5.0, "summary": "Unauthorized write"},
        headers=h_a,
    ).status_code == 403

    # Invite Viewer to Franchise A and verify RBAC blocks write actions (HTTP 403)
    inv = client.post(
        f"/api/v1/franchises/{fa_id}/invite",
        json={"email": "viewer_a@ipl.com", "role": "VIEWER"},
        headers=h_a,
    )
    assert inv.status_code == 201
    assert client.get(f"/api/v1/franchises/{fa_id}", headers=h_v).status_code == 200
    assert client.put(f"/api/v1/franchises/{fa_id}", json={"name": "Hacked"}, headers=h_v).status_code == 403
    assert client.post(
        f"/api/v1/franchises/{fa_id}/scouting",
        json={"player_id": 1, "rating": 8.0, "summary": "Viewer cannot write"},
        headers=h_v,
    ).status_code == 403


def test_player_intelligence_and_analytics_endpoints():
    tok = _register_and_login("analyst@ipl.com", "Data Analyst")
    h = {"Authorization": tok["Authorization"]}

    lst = client.get("/api/v1/players?min_runs=5000", headers=h)
    assert lst.status_code == 200 and lst.json()["total"] == 2

    srch = client.get("/api/v1/players/search?q=Kohli", headers=h)
    assert srch.status_code == 200 and srch.json()[0]["name"] == "V Kohli"

    cmp_r = client.get("/api/v1/players/compare?player_a_id=1&player_b_id=2", headers=h)
    assert cmp_r.status_code == 200 and "player_a" in cmp_r.json()

    st_r = client.get("/api/v1/players/1/statistics", headers=h)
    assert st_r.status_code == 200 and st_r.json()["runs"] == 8000

    sn_r = client.get("/api/v1/players/1/seasons", headers=h)
    assert sn_r.status_code == 200 and sn_r.json()[0]["season_year"] == 2024

    ov_r = client.get("/api/v1/analytics/overview", headers=h)
    assert ov_r.status_code == 200 and ov_r.json()["kpis"]["total_players"] == 2
