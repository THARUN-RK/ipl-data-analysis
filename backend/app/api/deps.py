"""Authentication and multi-tenant RBAC FastAPI dependencies."""

from __future__ import annotations

from typing import Callable

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.permissions import PermissionCode, has_permission
from app.core.security import decode_token
from app.database.session import get_db
from app.models.auth import User
from app.models.saas import Franchise, FranchiseMember

bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    creds: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    """Validate Bearer JWT access token and return the active User."""
    if creds is None or not creds.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing authentication token",
        )
    try:
        payload = decode_token(creds.credentials, expected_type="access")
        user_id = int(payload["sub"])
    except (jwt.PyJWTError, KeyError, ValueError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired authentication token",
        )

    user = db.get(User, user_id)
    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Inactive or non-existent user",
        )
    return user


def require_franchise_permission(
    permission: PermissionCode,
) -> Callable[[int, User, Session], tuple[Franchise, FranchiseMember | None]]:
    """Enforce tenant membership + RBAC permission for a franchise_id path param."""

    def _guard(
        franchise_id: int,
        current_user: User = Depends(get_current_user),
        db: Session = Depends(get_db),
    ) -> tuple[Franchise, FranchiseMember | None]:
        franchise = db.get(Franchise, franchise_id)
        if franchise is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Franchise not found")

        if current_user.is_super_admin:
            return franchise, None

        member = (
            db.query(FranchiseMember)
            .filter(
                FranchiseMember.franchise_id == franchise_id,
                FranchiseMember.user_id == current_user.id,
                FranchiseMember.is_active.is_(True),
            )
            .first()
        )
        if member is None:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied: you are not a member of this franchise workspace",
            )

        if not has_permission(member.role, permission):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Permission denied: role '{member.role}' lacks '{permission.value}'",
            )
        return franchise, member

    return _guard
