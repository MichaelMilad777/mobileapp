import time

from fastapi import APIRouter, Depends, Header, Request, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from .. import account, clock, crm_entitlement, notifications, profiles, security, tiers
from ..deps import current_user, get_config, get_db, get_v2
from ..errors import AppError
from ..models import ProfileVersion, User
from ..schemas import ProfileIn
from ..serializers import profile_out, subscription_out, user_out

router = APIRouter(tags=["me"])
LOOKUP_TTL = 3600


@router.get("/me")
async def me(user: User = Depends(current_user), db: AsyncSession = Depends(get_db), v2=Depends(get_v2)):
    await crm_entitlement.sync(db, v2, user)
    subs = await tiers.active_subscriptions(db, user.id)
    profile = await profiles.current_profile(db, user.id)
    result = {"user": user_out(user), "profile": profile_out(profile), "tier": tiers.highest_tier(subs),
              "tier_source": tiers.tier_source(subs),
              "subscriptions": [subscription_out(s) for s in subs], "crm_linked": bool(user.crm_cust_code)}
    # Last: a lost race on the one-shot marker rolls back and expires the loaded rows.
    result["pending_modal"] = await notifications.take_pending_modal(db, user.id, subs)
    return result


@router.delete("/me", status_code=204)
async def delete_me(x_delete_token: str = Header(""), user: User = Depends(current_user),
                    db: AsyncSession = Depends(get_db), config=Depends(get_config)):
    # 400, not 401: the session is fine, only the confirmation is missing or stale.
    if security.read_delete_token(config.jwt_secret, x_delete_token) != user.id:
        raise AppError(400, "أكّد حذف الحساب بكود جديد.")
    await db.commit()
    await account.delete_account(db, user)
    await db.commit()
    return Response(status_code=204)


@router.put("/me/profile")
async def save_profile(body: ProfileIn, user: User = Depends(current_user), db: AsyncSession = Depends(get_db)):
    await db.commit()
    previous = await profiles.current_profile(db, user.id)
    consent = (previous.data or {}).get("health_consent_at") if previous else None
    if not consent:
        if not body.health_consent:
            raise AppError(400, "لازم توافق على استخدام بياناتك الصحية عشان نحفظها.")
        consent = clock.now().isoformat()
    data = body.model_dump(exclude={"health_consent"})
    data["health_consent_at"] = consent
    row = await profiles.add_version(db, user.id, data)
    await db.commit()
    return profile_out(row)


@router.get("/me/profile/history")
async def profile_history(user: User = Depends(current_user), db: AsyncSession = Depends(get_db)):
    rows = await db.scalars(select(ProfileVersion).where(ProfileVersion.user_id == user.id)
                            .order_by(ProfileVersion.version))
    previous: dict = {}
    history = []
    for row in rows:
        changed = {k: {"old": previous.get(k), "new": row.data.get(k)}
                   for k in sorted(set(previous) | set(row.data))
                   if k != "health_consent_at" and previous.get(k) != row.data.get(k)}
        history.append({"version": row.version, "created_at": row.created_at, "source": row.source,
                        "changed_fields": list(changed), "changes": changed, "data": row.data})
        previous = row.data
    return history[::-1]


async def _cached(request: Request, key, loader):
    cache = request.app.state.lookup_cache
    hit = cache.get(key)
    if hit and hit[0] > time.monotonic():
        return hit[1]
    value = await loader()
    if len(cache) > 200:
        cache.clear()
    cache[key] = (time.monotonic() + LOOKUP_TTL, value)
    return value


@router.get("/lookups/governorates")
async def governorates(request: Request, user: User = Depends(current_user), v2=Depends(get_v2)):
    return await _cached(request, "gov", v2.governorates)


@router.get("/lookups/areas")
async def areas(request: Request, governorate_id: int, user: User = Depends(current_user), v2=Depends(get_v2)):
    return await _cached(request, ("areas", governorate_id), lambda: v2.areas(governorate_id))
