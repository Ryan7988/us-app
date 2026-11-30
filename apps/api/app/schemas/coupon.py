from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.common import UTCDateTime


class CouponIn(BaseModel):
    title: str = Field(min_length=1, max_length=50)
    owner: Literal["me", "partner"] = "partner"
    count: int = Field(default=1, ge=0, le=999)
    emoji: str = Field(default="🎟️", min_length=1, max_length=16)


class CouponPatch(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=50)
    emoji: str | None = Field(default=None, min_length=1, max_length=16)
    count: int | None = Field(default=None, ge=0, le=999)
    owner: Literal["me", "partner"] | None = None


class CouponAdjust(BaseModel):
    delta: int = Field(ge=-10, le=10)


class CouponOut(BaseModel):
    id: str
    owner_id: str
    title: str
    emoji: str
    count: int
    created_by: str
    created_at: UTCDateTime
    updated_at: UTCDateTime


class CouponLogOut(BaseModel):
    id: str
    coupon_id: str | None
    owner_id: str
    title: str
    emoji: str
    delta: int
    action: str
    by_user: str
    created_at: UTCDateTime
