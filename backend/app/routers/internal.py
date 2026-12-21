"""Webhooks from v2. Loopback only: anything that came through a reverse proxy is refused."""
import logging
from datetime import timedelta

from fastapi import APIRouter, Depends, Request
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from .. import clock, security, tiers
from ..deps import get_db
from ..errors import AppError
from ..models import Subscription, SupportRequest, User, V2Event
from ..schemas import V2EventIn


async def internal_auth(request: Request):
    if "x-forwarded-for" in request.headers:
        raise AppError(403, "غير مسموح.")
    scheme, _, token = request.headers.get("authorization", "").partition(" ")
    if scheme.lower() != "bearer" or not security.same_secret(token, request.app.state.settings.v2_webhook_token):
        raise AppError(401, "غير مصرح.")


router = APIRouter(prefix="/internal/v2", tags=["internal"], dependencies=[Depends(internal_auth)])

log = logging.getLogger("app.internal")

# v2 delivery_state: pending_revision, ready_to_print, in_delivery, delivered, returned, return_received.
# Only the ones listed here notify the customer.
DELIVERY_PUSH = {"in_delivery": "طلبك خرج للتوصيل", "delivered": "طلبك وصل، بالهنا والشفا"}


async def _order(db: AsyncSession, data: dict) -> Subscription:
    subscription = await db.scalar(select(Subscription).where(
        Subscription.crm_order_code == str(data.get("order_code", ""))).with_for_update())
    if subscription is None:  # not recorded, so v2 can retry
        raise AppError(404, "الطلب غير معروف.")
    return subscription


async def _handle(db: AsyncSession, event: V2EventIn) -> tuple[int, str, str, dict] | None:
    """Apply the event and return the push to send (user_id, title, body, data)."""
    data = event.data
    if event.type == "order.paid":
        sub = await _order(db, data)
        if sub.status != "awaiting_payment":
            if sub.status == "cancelled":
                log.warning("order.paid for cancelled order %s: needs manual follow-up", sub.crm_order_code)
            return None
        sub.status = "active"
        sub.starts_at = clock.now()
        sub.ends_at = sub.starts_at + timedelta(days=tiers.SUBSCRIPTION_DAYS)
        return (sub.user_id, "تم تفعيل باقتك", f"باقة {tiers.NAMES[sub.tier]} شغالة لمدة ٣٠ يوم.",
                {"type": "subscription"})
    if event.type == "order.cancelled":
        sub = await _order(db, data)
        if sub.status in ("awaiting_payment", "active"):
            sub.status = "cancelled"
        return None
    if event.type == "order.status":
        sub = await _order(db, data)
        text = DELIVERY_PUSH.get(str(data.get("delivery_state", "")).lower())
        return (sub.user_id, "متابعة طلبك", text, {"type": "order"}) if text else None
    if event.type == "request.answered":
        row = await db.get(SupportRequest, int(data.get("request_id") or 0))
        if row is None:
            raise AppError(404, "الطلب غير معروف.")
        return row.user_id, "تم الرد عليك", "في رد جديد على طلبك.", {"type": "request", "id": row.id}
    if event.type == "chat.staff_message":
        # The contract sends app_user_id; the spec calls it user_id.
        user = await db.get(User, int(data.get("app_user_id") or data.get("user_id") or 0))
        if user is None:
            raise AppError(404, "العميل غير معروف.")
        if user.is_deleted:
            return None
        return user.id, "رسالة جديدة", "فريق الدعم بعتلك رسالة.", {"type": "chat"}
    return None  # unknown types are recorded and ignored


@router.post("/events")
async def receive(event: V2EventIn, request: Request, db: AsyncSession = Depends(get_db)):
    db.add(V2Event(event_id=event.event_id, type=event.type, payload=event.data))
    try:
        await db.flush()
    except IntegrityError:
        await db.rollback()
        return {"status": "duplicate"}
    try:
        push = await _handle(db, event)
    except (TypeError, ValueError):
        raise AppError(422, "بيانات الحدث غير صحيحة.")
    await db.commit()
    if push:
        await request.app.state.pusher.send(db, *push)
    return {"status": "ok"}
