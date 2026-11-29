"""Export all ORM models so SQLAlchemy & Alembic register every table."""

from app.models.auction import AuctionBid, AuctionEvent, AuctionPlayer, AuctionRule, AuctionTransaction
from app.models.auth import RefreshToken, User
from app.models.franchise_mgmt import BudgetAllocation, RetentionHistory, Squad, SquadPlayer
from app.models.ipl import Delivery, Match, Player, PlayerImage, PlayerSeason, PlayerStatistic, Team, Venue
from app.models.saas import Franchise, FranchiseMember, Invitation, Organization, Permission, Role
from app.models.scouting import PlayerRecommendation, ScoutingReport
from app.models.system import AuditLog, Notification

__all__ = [
    "User",
    "RefreshToken",
    "Organization",
    "Franchise",
    "FranchiseMember",
    "Role",
    "Permission",
    "Invitation",
    "Venue",
    "Team",
    "Player",
    "PlayerImage",
    "PlayerStatistic",
    "PlayerSeason",
    "Match",
    "Delivery",
    "AuctionEvent",
    "AuctionPlayer",
    "AuctionBid",
    "AuctionTransaction",
    "AuctionRule",
    "Squad",
    "SquadPlayer",
    "RetentionHistory",
    "BudgetAllocation",
    "ScoutingReport",
    "PlayerRecommendation",
    "AuditLog",
    "Notification",
]
