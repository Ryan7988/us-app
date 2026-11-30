from fastapi import APIRouter, BackgroundTasks, HTTPException, Query, status
from sqlmodel import col, select

from app.core.deps import CurrentUser, SessionDep
from app.core.time import utcnow
from app.models import Coupon, CouponLog, User
from app.schemas.coupon import CouponAdjust, CouponIn, CouponLogOut, CouponOut, CouponPatch
from app.services import notify
from app.services.people import partner_id
from app.services.push import PushMessage

router = APIRouter(prefix="/coupons", tags=["coupons"])


def _owner(session: SessionDep, user: User, owner: str) -> str:
    if owner == "me":
        return user.id
    pid = partner_id(session, user.id)
    if pid is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "還沒有另一個帳號")
    return pid


def _get(session: SessionDep, coupon_id: str) -> Coupon:
    c = session.get(Coupon, coupon_id)
    if c is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "找不到這張券")
    return c


def _log(session: SessionDep, c: Coupon, delta: int, action: str, by: str) -> None:
    session.add(
        CouponLog(
            coupon_id=c.id,
            owner_id=c.owner_id,
            title=c.title,
            emoji=c.emoji,
            delta=delta,
            action=action,
            by_user=by,
        )
    )


@router.get("", response_model=list[CouponOut])
def list_coupons(_: CurrentUser, session: SessionDep):
    return session.exec(select(Coupon).order_by(col(Coupon.created_at))).all()


@router.get("/logs", response_model=list[CouponLogOut])
def list_logs(_: CurrentUser, session: SessionDep, limit: int = Query(default=30, ge=1, le=200)):
    return session.exec(
        select(CouponLog)
        .where(col(CouponLog.action).in_(("created", "used")))
        .order_by(col(CouponLog.created_at).desc())
        .limit(limit)
    ).all()


@router.post("", response_model=CouponOut, status_code=status.HTTP_201_CREATED)
def create_coupon(body: CouponIn, user: CurrentUser, session: SessionDep, bg: BackgroundTasks):
    c = Coupon(
        owner_id=_owner(session, user, body.owner),
        title=body.title.strip(),
        emoji=body.emoji.strip(),
        count=body.count,
        created_by=user.id,
    )
    session.add(c)
    session.flush()
    _log(session, c, body.count, "created", user.id)
    session.commit()
    session.refresh(c)
    notify.ws(bg, "coupon.changed", {"id": c.id})
    if c.owner_id != user.id and c.count > 0:
        notify.push(
            bg,
            [c.owner_id],
            PushMessage(
                f"🎁 {user.display_name} 送你 {c.count} 張{c.title}", "", "/coupons", tag="coupon"
            ),
        )
    return c


@router.post("/{coupon_id}/use", response_model=CouponOut)
def use_coupon(coupon_id: str, user: CurrentUser, session: SessionDep, bg: BackgroundTasks):
    """使用一張券：數量 -1、寫進紀錄、通知對方。"""
    c = _get(session, coupon_id)
    if c.count <= 0:
        raise HTTPException(status.HTTP_409_CONFLICT, "這張券已經用完了")
    c.count -= 1
    c.updated_at = utcnow()
    session.add(c)
    _log(session, c, -1, "used", user.id)
    session.commit()
    session.refresh(c)
    notify.ws(bg, "coupon.changed", {"id": c.id})
    owner = session.get(User, c.owner_id)
    who = (
        user.display_name
        if c.owner_id == user.id
        else f"{user.display_name}（幫{owner.display_name if owner else '對方'}記錄）"
    )
    notify.push(
        bg,
        [partner_id(session, user.id)],
        PushMessage(
            f"{c.emoji} {who} 使用了 1 張{c.title}",
            f"還剩 {c.count} 張",
            "/coupons",
            tag=f"coupon-{c.id}",
        ),
    )
    return c


@router.post("/{coupon_id}/adjust", response_model=CouponOut)
def adjust(
    coupon_id: str, body: CouponAdjust, _: CurrentUser, session: SessionDep, bg: BackgroundTasks
):
    """＋ / −：只是修正數量（不寫紀錄、不推播），最少是 0。"""
    c = _get(session, coupon_id)
    new = max(0, c.count + body.delta)
    if new != c.count:
        c.count = new
        c.updated_at = utcnow()
        session.add(c)
        session.commit()
        session.refresh(c)
        notify.ws(bg, "coupon.changed", {"id": c.id})
    return c


@router.patch("/{coupon_id}", response_model=CouponOut)
def update_coupon(
    coupon_id: str, body: CouponPatch, user: CurrentUser, session: SessionDep, bg: BackgroundTasks
):
    c = _get(session, coupon_id)
    data = body.model_dump(exclude_unset=True, exclude_none=True)
    if "owner" in data:
        c.owner_id = _owner(session, user, data.pop("owner"))
    for k, v in data.items():
        setattr(c, k, v.strip() if isinstance(v, str) else v)
    c.updated_at = utcnow()
    session.add(c)
    session.commit()
    session.refresh(c)
    notify.ws(bg, "coupon.changed", {"id": c.id})
    return c


@router.delete("/{coupon_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_coupon(
    coupon_id: str, user: CurrentUser, session: SessionDep, bg: BackgroundTasks
) -> None:
    c = _get(session, coupon_id)
    session.delete(c)
    session.commit()
    notify.ws(bg, "coupon.changed", {"id": coupon_id})
