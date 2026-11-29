"""Franchise workspace, membership, invitation, and scouting schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.core.permissions import RoleName


class FranchiseCreate(BaseModel):
    name: str = Field(min_length=2, max_length=150)
    short_code: str = Field(min_length=2, max_length=16)
    home_city: Optional[str] = Field(default=None, max_length=100)
    budget_cap_cr: float = Field(default=120.0, ge=10.0, le=500.0)


class FranchiseUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=150)
    short_code: Optional[str] = Field(default=None, min_length=2, max_length=16)
    home_city: Optional[str] = Field(default=None, max_length=100)
    budget_cap_cr: Optional[float] = Field(default=None, ge=10.0, le=500.0)


class FranchiseResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    short_code: str
    slug: str
    home_city: Optional[str]
    budget_cap_cr: float
    owner_user_id: int
    my_role: Optional[str] = None
    created_at: datetime


class InviteMemberRequest(BaseModel):
    email: EmailStr
    role: RoleName = RoleName.SCOUT


class MemberResponse(BaseModel):
    user_id: int
    email: str
    full_name: str
    role: str
    is_active: bool


class InvitationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    franchise_id: int
    email: str
    role: str
    status: str
    expires_at: datetime


class ScoutingReportCreate(BaseModel):
    player_id: int
    rating: float = Field(ge=1.0, le=10.0)
    summary: str = Field(min_length=3, max_length=2000)
    target_price_cr: Optional[float] = Field(default=None, ge=0.1, le=100.0)


class ScoutingReportResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    franchise_id: int
    player_id: int
    author_user_id: int
    rating: float
    summary: str
    target_price_cr: Optional[float]
    created_at: datetime
