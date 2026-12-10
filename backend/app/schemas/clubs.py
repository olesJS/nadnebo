from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, StringConstraints

from app.models.enums import ClubRole, MembershipStatus

ClubName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
City = Annotated[str, StringConstraints(strip_whitespace=True, max_length=80)]
Description = Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)]


class ClubIn(BaseModel):
    name: ClubName
    city: City | None = None
    description: Description | None = None


class MembershipOut(BaseModel):
    club_role: ClubRole
    status: MembershipStatus


class ClubOut(BaseModel):
    id: int
    name: str
    city: str | None
    description: str | None
    created_at: datetime
    member_count: int  # approved members, organizers included
    my_membership: MembershipOut | None  # null for guests and strangers


class MemberOut(MembershipOut):
    user_id: int
    display_name: str
    joined_at: datetime  # when the request was sent; reset to the approval time


class MembershipDecision(BaseModel):
    status: Literal[MembershipStatus.approved, MembershipStatus.rejected]
