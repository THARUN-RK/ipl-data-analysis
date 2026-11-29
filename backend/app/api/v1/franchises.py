"""Multi-tenant Franchise Workspace, Membership, Invitation, and Scouting APIs."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import re
import secrets
from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_franchise_permission
from app.core.permissions import PermissionCode, RoleName
from app.database.session import get_db
from app.models.auth import User
from app.models.saas import Franchise, FranchiseMember, Invitation
from app.models.scouting import ScoutingReport
from app.models.system import AuditLog
from app.schemas.franchise import (
    FranchiseCreate,
    FranchiseResponse,
    FranchiseUpdate,
    InvitationResponse,
    InviteMemberRequest,
    MemberResponse,
    ScoutingReportCreate,
    ScoutingReportResponse,
)

router = APIRouter(prefix="/franchises", tags=["Franchise Workspaces"])


def _slugify(name: str) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "franchise"
    return f"{base}-{secrets.token_hex(3)}"


@router.post("", response_model=FranchiseResponse, status_code=status.HTTP_201_CREATED)
def create_franchise(
    payload: FranchiseCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> FranchiseResponse:
    """Create a private franchise workspace and assign creator as FRANCHISE_OWNER."""
    franchise = Franchise(
        name=payload.name.strip(),
        short_code=payload.short_code.strip().upper(),
        slug=_slugify(payload.name),
        home_city=payload.home_city,
        budget_cap_cr=payload.budget_cap_cr,
        owner_user_id=current_user.id,
    )
    db.add(franchise)
    db.flush()

    db.add(
        FranchiseMember(
            franchise_id=franchise.id,
            user_id=current_user.id,
            role=RoleName.FRANCHISE_OWNER.value,
        )
    )
    db.add(
        AuditLog(
            franchise_id=franchise.id,
            user_id=current_user.id,
            action="FRANCHISE_CREATE",
            resource="franchises",
            details=franchise.name,
        )
    )
    db.commit()
    db.refresh(franchise)
    return FranchiseResponse(
        id=franchise.id,
        name=franchise.name,
        short_code=franchise.short_code,
        slug=franchise.slug,
        home_city=franchise.home_city,
        budget_cap_cr=franchise.budget_cap_cr,
        owner_user_id=franchise.owner_user_id,
        my_role=RoleName.FRANCHISE_OWNER.value,
        created_at=franchise.created_at,
    )


@router.get("", response_model=List[FranchiseResponse])
def list_my_franchises(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[FranchiseResponse]:
    """List only franchises the authenticated user belongs to (tenant-isolated)."""
    if current_user.is_super_admin:
        rows = db.query(Franchise).all()
        return [
            FranchiseResponse(
                id=f.id,
                name=f.name,
                short_code=f.short_code,
                slug=f.slug,
                home_city=f.home_city,
                budget_cap_cr=f.budget_cap_cr,
                owner_user_id=f.owner_user_id,
                my_role=RoleName.SUPER_ADMIN.value,
                created_at=f.created_at,
            )
            for f in rows
        ]

    memberships = (
        db.query(Franchise, FranchiseMember.role)
        .join(FranchiseMember, Franchise.id == FranchiseMember.franchise_id)
        .filter(FranchiseMember.user_id == current_user.id, FranchiseMember.is_active.is_(True))
        .all()
    )
    return [
        FranchiseResponse(
            id=f.id,
            name=f.name,
            short_code=f.short_code,
            slug=f.slug,
            home_city=f.home_city,
            budget_cap_cr=f.budget_cap_cr,
            owner_user_id=f.owner_user_id,
            my_role=role,
            created_at=f.created_at,
        )
        for f, role in memberships
    ]


@router.get("/{franchise_id}", response_model=FranchiseResponse)
def get_franchise(
    ctx: tuple[Franchise, FranchiseMember | None] = Depends(require_franchise_permission(PermissionCode.FRANCHISE_READ)),
) -> FranchiseResponse:
    """Fetch franchise details (enforces membership)."""
    f, member = ctx
    return FranchiseResponse(
        id=f.id,
        name=f.name,
        short_code=f.short_code,
        slug=f.slug,
        home_city=f.home_city,
        budget_cap_cr=f.budget_cap_cr,
        owner_user_id=f.owner_user_id,
        my_role=member.role if member else RoleName.SUPER_ADMIN.value,
        created_at=f.created_at,
    )


@router.put("/{franchise_id}", response_model=FranchiseResponse)
def update_franchise(
    payload: FranchiseUpdate,
    ctx: tuple[Franchise, FranchiseMember | None] = Depends(require_franchise_permission(PermissionCode.FRANCHISE_UPDATE)),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> FranchiseResponse:
    """Update franchise workspace settings (FRANCHISE_OWNER or SUPER_ADMIN only)."""
    f, member = ctx
    if payload.name is not None:
        f.name = payload.name.strip()
    if payload.short_code is not None:
        f.short_code = payload.short_code.strip().upper()
    if payload.home_city is not None:
        f.home_city = payload.home_city
    if payload.budget_cap_cr is not None:
        f.budget_cap_cr = payload.budget_cap_cr

    db.add(AuditLog(franchise_id=f.id, user_id=current_user.id, action="FRANCHISE_UPDATE", resource="franchises"))
    db.commit()
    db.refresh(f)
    return FranchiseResponse(
        id=f.id,
        name=f.name,
        short_code=f.short_code,
        slug=f.slug,
        home_city=f.home_city,
        budget_cap_cr=f.budget_cap_cr,
        owner_user_id=f.owner_user_id,
        my_role=member.role if member else RoleName.SUPER_ADMIN.value,
        created_at=f.created_at,
    )


@router.post("/{franchise_id}/invite", response_model=InvitationResponse, status_code=status.HTTP_201_CREATED)
def invite_member(
    payload: InviteMemberRequest,
    ctx: tuple[Franchise, FranchiseMember | None] = Depends(require_franchise_permission(PermissionCode.MEMBERS_MANAGE)),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Invitation:
    """Invite a user by email and assign their role; auto-links if user already exists."""
    franchise, _ = ctx
    email_norm = payload.email.strip().lower()

    existing_user = db.query(User).filter(User.email == email_norm).first()
    inv_status = "ACCEPTED" if existing_user else "PENDING"

    if existing_user:
        membership = (
            db.query(FranchiseMember)
            .filter(FranchiseMember.franchise_id == franchise.id, FranchiseMember.user_id == existing_user.id)
            .first()
        )
        if membership:
            membership.role = payload.role.value
            membership.is_active = True
        else:
            db.add(FranchiseMember(franchise_id=franchise.id, user_id=existing_user.id, role=payload.role.value))

    inv = Invitation(
        franchise_id=franchise.id,
        email=email_norm,
        role=payload.role.value,
        token=secrets.token_urlsafe(24),
        status=inv_status,
        invited_by_user_id=current_user.id,
        expires_at=datetime.now(timezone.utc) + timedelta(days=7),
    )
    db.add(inv)
    db.add(AuditLog(franchise_id=franchise.id, user_id=current_user.id, action="MEMBER_INVITE", resource="invitations", details=email_norm))
    db.commit()
    db.refresh(inv)
    return inv


@router.get("/{franchise_id}/members", response_model=List[MemberResponse])
def list_members(
    ctx: tuple[Franchise, FranchiseMember | None] = Depends(require_franchise_permission(PermissionCode.FRANCHISE_READ)),
    db: Session = Depends(get_db),
) -> List[MemberResponse]:
    """List active members of the franchise workspace."""
    franchise, _ = ctx
    rows = (
        db.query(User, FranchiseMember)
        .join(FranchiseMember, User.id == FranchiseMember.user_id)
        .filter(FranchiseMember.franchise_id == franchise.id, FranchiseMember.is_active.is_(True))
        .all()
    )
    return [
        MemberResponse(user_id=u.id, email=u.email, full_name=u.full_name, role=m.role, is_active=m.is_active)
        for u, m in rows
    ]


@router.delete("/{franchise_id}/members/{user_id}", status_code=status.HTTP_200_OK)
def remove_member(
    user_id: int,
    ctx: tuple[Franchise, FranchiseMember | None] = Depends(require_franchise_permission(PermissionCode.MEMBERS_MANAGE)),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    """Remove a member from the franchise workspace (cannot remove owner)."""
    franchise, _ = ctx
    if user_id == franchise.owner_user_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cannot remove franchise owner")

    member = (
        db.query(FranchiseMember)
        .filter(FranchiseMember.franchise_id == franchise.id, FranchiseMember.user_id == user_id)
        .first()
    )
    if member is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Member not found")

    db.delete(member)
    db.add(AuditLog(franchise_id=franchise.id, user_id=current_user.id, action="MEMBER_REMOVE", resource="franchise_members", details=str(user_id)))
    db.commit()
    return {"message": "Member removed"}


@router.post("/{franchise_id}/scouting", response_model=ScoutingReportResponse, status_code=status.HTTP_201_CREATED)
def create_scouting_report(
    payload: ScoutingReportCreate,
    ctx: tuple[Franchise, FranchiseMember | None] = Depends(require_franchise_permission(PermissionCode.SCOUTING_WRITE)),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ScoutingReport:
    """Create a private franchise scouting report (strictly tenant-isolated)."""
    franchise, _ = ctx
    report = ScoutingReport(
        franchise_id=franchise.id,
        player_id=payload.player_id,
        author_user_id=current_user.id,
        rating=payload.rating,
        summary=payload.summary.strip(),
        target_price_cr=payload.target_price_cr,
    )
    db.add(report)
    db.commit()
    db.refresh(report)
    return report


@router.get("/{franchise_id}/scouting", response_model=List[ScoutingReportResponse])
def list_scouting_reports(
    ctx: tuple[Franchise, FranchiseMember | None] = Depends(require_franchise_permission(PermissionCode.SCOUTING_READ)),
    db: Session = Depends(get_db),
) -> List[ScoutingReport]:
    """List private scouting reports scoped strictly to the authorized franchise."""
    franchise, _ = ctx
    return (
        db.query(ScoutingReport)
        .filter(ScoutingReport.franchise_id == franchise.id)
        .order_by(ScoutingReport.created_at.desc())
        .all()
    )
