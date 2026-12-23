import logging
from datetime import timedelta
from uuid import uuid4

from fastapi import APIRouter, Depends
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from .. import profiles
from ..deps import current_user, get_config, get_db, get_v2, lock_user
from ..errors import AppError
from ..models import PushToken, Subscription, User
from .. import clock
from ..schemas import CheckoutIn, PushRegisterIn
from ..serializers import subscription_out

router = APIRouter(tags=["subscriptions"])
log = logging.getLogger("app.subscriptions")

CHECKOUT_REUSE_WINDOW = timedelta(hours=24)


def _payment_url(url: str, fallback_base: str) -> str:
    if url.startswith(("https://", "http://")):
        return url
    log.warning("v2 returned a relative payment_url; it should be absolute")
    return f"{fallback_base.rstrip('/')}/{url.lstrip('/')}" if fallback_base else url


@router.post("/subscriptions/checkout", status_code=201)
async def checkout(body: CheckoutIn, user: User = Depends(current_user), db: AsyncSession = Depends(get_db),
                   v2=Depends(get_v2), config=Depends(get_config)):
    profile = await profiles.current_profile(db, user.id)
    data = profile.data if profile else {}
    if not (data.get("governorate_id") and data.get("area_id") and (data.get("address") or "").strip()):
        raise AppError(400, "كمّل بياناتك والعنوان (المحافظة والمنطقة) الأول عشان نقدر نوصلك الطرد.")
    if not user.crm_cust_code:
        link = await v2.link_customer({
            "app_user_id": user.id, "normalized_phone": user.normalized_phone,
            "governorate_id": data["governorate_id"], "area_id": data["area_id"], "address": data["address"]})
        user.crm_cust_code = str(link["cust_code"])
        await db.commit()
    await db.commit()
    await lock_user(db, user.id)
    subscription = await db.scalar(select(Subscription).where(
        Subscription.user_id == user.id, Subscription.tier == body.tier,
        Subscription.payment_method == body.payment_method, Subscription.status == "awaiting_payment",
        Subscription.created_at > clock.now() - CHECKOUT_REUSE_WINDOW,
    ).order_by(Subscription.id.desc()).limit(1))
    if subscription is None:
        # Saved before calling v2: its id is the idempotency key, so a retry after a lost
        # response gets the same v2 order. The placeholder code and empty URL mark it unfinished.
        subscription = Subscription(user_id=user.id, tier=body.tier, payment_method=body.payment_method,
                                    crm_order_code=f"pending-{uuid4().hex}", payment_url="")
        db.add(subscription)
    await db.commit()
    if not subscription.payment_url:
        order = await v2.create_app_order({
            "app_user_id": user.id, "cust_code": user.crm_cust_code, "tier": body.tier,
            "payment_method": body.payment_method, "profile_snapshot": data},
            idempotency_key=str(subscription.id))
        subscription.crm_order_code = str(order["order_code"])
        subscription.payment_url = _payment_url(order["payment_url"], config.public_pay_base_url)
        await db.commit()
    return {"subscription_id": subscription.id, "payment_url": subscription.payment_url}


@router.get("/subscriptions")
async def list_subscriptions(user: User = Depends(current_user), db: AsyncSession = Depends(get_db)):
    rows = await db.scalars(select(Subscription)
                            .where(Subscription.user_id == user.id,
                                   or_(Subscription.payment_url != "", Subscription.source == "crm"))
                            .order_by(Subscription.id.desc()))
    return [subscription_out(s) for s in rows]


@router.post("/push/register", status_code=204)
async def register_push(body: PushRegisterIn, user: User = Depends(current_user),
                        db: AsyncSession = Depends(get_db)):
    await lock_user(db, user.id)
    row = await db.scalar(select(PushToken).where(PushToken.expo_token == body.expo_token))
    if row is None:
        row = PushToken(expo_token=body.expo_token)
        db.add(row)
    row.user_id, row.platform, row.last_seen_at = user.id, body.platform, clock.now()
    await db.commit()
