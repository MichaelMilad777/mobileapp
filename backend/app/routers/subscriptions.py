from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from .. import profiles
from ..deps import current_user, get_config, get_db, get_v2, lock_user
from ..errors import AppError
from ..models import PushToken, Subscription, User
from .. import clock
from ..schemas import CheckoutIn, PushRegisterIn
from ..serializers import subscription_out

router = APIRouter(tags=["subscriptions"])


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
    order = await v2.create_app_order({
        "app_user_id": user.id, "cust_code": user.crm_cust_code, "tier": body.tier,
        "payment_method": body.payment_method, "profile_snapshot": data})
    url = order["payment_url"]
    if url.startswith("/") and config.public_pay_base_url:
        url = config.public_pay_base_url.rstrip("/") + url
    subscription = Subscription(user_id=user.id, tier=body.tier, crm_order_code=str(order["order_code"]),
                                payment_method=body.payment_method, payment_url=url)
    db.add(subscription)
    await db.commit()
    return {"subscription_id": subscription.id, "payment_url": url}


@router.get("/subscriptions")
async def list_subscriptions(user: User = Depends(current_user), db: AsyncSession = Depends(get_db)):
    rows = await db.scalars(select(Subscription).where(Subscription.user_id == user.id)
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
