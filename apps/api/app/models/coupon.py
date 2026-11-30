from datetime import datetime

from sqlmodel import Field, SQLModel

from app.core.time import utcnow
from app.models.base import TimestampMixin, new_id


class Coupon(TimestampMixin, table=True):
    """券：持有人可以拿來要求對方做某件事（例如按摩券）。"""

    __tablename__ = "coupons"

    id: str = Field(default_factory=new_id, primary_key=True, max_length=36)
    owner_id: str = Field(foreign_key="users.id", index=True, max_length=36)  # 誰手上的
    title: str = Field(max_length=50)
    emoji: str = Field(default="🎟️", max_length=16)
    count: int = Field(default=1, ge=0)
    created_by: str = Field(foreign_key="users.id", max_length=36)


class CouponLog(SQLModel, table=True):
    """數量變動紀錄：誰用了 / 誰送了幾張。"""

    __tablename__ = "coupon_logs"

    id: str = Field(default_factory=new_id, primary_key=True, max_length=36)
    coupon_id: str | None = Field(default=None, max_length=36)
    owner_id: str = Field(max_length=36)
    title: str = Field(max_length=50)
    emoji: str = Field(default="🎟️", max_length=16)
    delta: int  # +1 送出 / -1 使用；新增時為初始數量；刪除時為 0
    action: str = Field(max_length=10)  # created / adjust / deleted / edited
    by_user: str = Field(max_length=36)
    created_at: datetime = Field(default_factory=utcnow, index=True)
