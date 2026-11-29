"""Centralized Role-Based Access Control (RBAC) and multi-tenant permission guards."""

from __future__ import annotations

from enum import Enum
from typing import Dict, Set


class RoleName(str, Enum):
    SUPER_ADMIN = "SUPER_ADMIN"
    FRANCHISE_OWNER = "FRANCHISE_OWNER"
    AUCTION_MANAGER = "AUCTION_MANAGER"
    DATA_ANALYST = "DATA_ANALYST"
    SCOUT = "SCOUT"
    VIEWER = "VIEWER"


class PermissionCode(str, Enum):
    PLATFORM_MANAGE = "platform:manage"
    FRANCHISE_READ = "franchise:read"
    FRANCHISE_UPDATE = "franchise:update"
    MEMBERS_MANAGE = "members:manage"
    AUCTION_MANAGE = "auction:manage"
    BUDGET_VIEW = "budget:view"
    ANALYTICS_READ = "analytics:read"
    ANALYTICS_EXPORT = "analytics:export"
    SCOUTING_READ = "scouting:read"
    SCOUTING_WRITE = "scouting:write"


ROLE_PERMISSIONS: Dict[RoleName, Set[PermissionCode]] = {
    RoleName.SUPER_ADMIN: set(PermissionCode),
    RoleName.FRANCHISE_OWNER: {
        PermissionCode.FRANCHISE_READ,
        PermissionCode.FRANCHISE_UPDATE,
        PermissionCode.MEMBERS_MANAGE,
        PermissionCode.AUCTION_MANAGE,
        PermissionCode.BUDGET_VIEW,
        PermissionCode.ANALYTICS_READ,
        PermissionCode.ANALYTICS_EXPORT,
        PermissionCode.SCOUTING_READ,
        PermissionCode.SCOUTING_WRITE,
    },
    RoleName.AUCTION_MANAGER: {
        PermissionCode.FRANCHISE_READ,
        PermissionCode.AUCTION_MANAGE,
        PermissionCode.BUDGET_VIEW,
        PermissionCode.ANALYTICS_READ,
        PermissionCode.SCOUTING_READ,
    },
    RoleName.DATA_ANALYST: {
        PermissionCode.FRANCHISE_READ,
        PermissionCode.ANALYTICS_READ,
        PermissionCode.ANALYTICS_EXPORT,
        PermissionCode.SCOUTING_READ,
    },
    RoleName.SCOUT: {
        PermissionCode.FRANCHISE_READ,
        PermissionCode.ANALYTICS_READ,
        PermissionCode.SCOUTING_READ,
        PermissionCode.SCOUTING_WRITE,
    },
    RoleName.VIEWER: {
        PermissionCode.FRANCHISE_READ,
        PermissionCode.ANALYTICS_READ,
        PermissionCode.SCOUTING_READ,
    },
}


def has_permission(role: str, permission: PermissionCode) -> bool:
    """Return True if the given role grants the requested permission."""
    try:
        role_enum = RoleName(role)
    except ValueError:
        return False
    return permission in ROLE_PERMISSIONS.get(role_enum, set())
