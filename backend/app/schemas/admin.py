from datetime import datetime
from decimal import Decimal
from typing import Annotated, Self

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from app.models.enums import UserRole

Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Source = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)]
# CelesTrak GROUP names; the same string is the group's code (and its import_runs source).
GroupName = Annotated[
    str, StringConstraints(strip_whitespace=True, to_lower=True, pattern=r"^[A-Za-z0-9-]{1,50}$")
]
# A CelesTrak group is requested at most once per 2 h
RefreshHours = Annotated[int, Field(ge=2, le=168)]


class AdminUserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    display_name: str
    role: UserRole
    is_blocked: bool
    created_at: datetime


class AdminUserPage(BaseModel):
    items: list[AdminUserOut]
    total: int
    page: int
    page_size: int


class AdminUserPatch(BaseModel):
    role: UserRole | None = None
    is_blocked: bool | None = None


class AdminSatelliteOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    norad_id: int
    name: str
    std_magnitude: float | None
    std_mag_source: str | None
    is_featured: bool


class AdminSatellitePage(BaseModel):
    items: list[AdminSatelliteOut]
    total: int
    page: int
    page_size: int


class AdminSatellitePatch(BaseModel):
    """Only the sent fields change; `std_magnitude: null` clears the value."""

    std_magnitude: Annotated[Decimal, Field(ge=-30, le=30, decimal_places=2)] | None = None
    std_mag_source: Source | None = None
    is_featured: bool | None = None

    @model_validator(mode="after")
    def magnitude_needs_source(self) -> Self:
        if self.std_magnitude is not None and self.std_mag_source is None:
            raise ValueError("std_mag_source is required with std_magnitude")
        return self


class GroupOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str
    title: str
    celestrak_group: str
    refresh_hours: int
    is_active: bool
    satellite_count: int = 0


class GroupCreate(BaseModel):
    celestrak_group: GroupName
    title: Title
    refresh_hours: RefreshHours = 6
    is_active: bool = True


class GroupPatch(BaseModel):
    title: Title | None = None
    refresh_hours: RefreshHours | None = None
    is_active: bool | None = None


class ModelSettingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    key: str
    value: float
    description: str | None
    updated_at: datetime


class ModelSettingPatch(BaseModel):
    value: Annotated[Decimal, Field(ge=0, le=1000)]
