"""Static tier config, effective tier and feature gating."""
from datetime import timedelta

from fastapi import Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from . import clock
from .deps import current_user, get_db
from .errors import AppError
from .models import Subscription, User

ORDER = ["free", "pro", "plus", "vip"]
SUBSCRIPTION_DAYS = 30
REQUEST_LIMIT_WINDOW = timedelta(days=7)
# Requests per rolling window. Tiers not listed (plus/vip, which have chat) are unlimited.
REQUEST_LIMITS = {"pro": 1}

_OWN_FEATURES = {
    "free": ["بياناتك الصحية ومزامنة الصحة", "بدائل الوجبات", "متابعة المياه والخطوات", "الوزن الأسبوعي",
             "حاسبة السعرات ودليل سعرات الأكل", "حاسبة الوزن المثالي واحتياجك اليومي", "عروض الترقية"],
    "pro": ["📦 طرد شهري من المكملات والأعشاب بيتبعت للعنوان المسجل", "متابعة الدورة وعلاقتها باحتباس المياه (للسيدات)", "خطة اليوم والجرعات", "المتابعة الأسبوعية",
            "طلب أو شكوى أو استفسار (مرة كل ٧ أيام، والرد خلال ٢٤ ساعة)"],
    "plus": ["شات مع الدعم", "طلبات وشكاوى من غير حد"],
    "vip": ["📦 طرد أكبر بيتبعت للعنوان المسجل"],
}
NAMES = {"free": "المجانية", "pro": "برو", "plus": "بلس", "vip": "VIP"}
PRICES = {"free": 0, "pro": 1500, "plus": 3000, "vip": 5000}


def tier_list() -> list[dict]:
    features: list[str] = []
    result = []
    for tier in ORDER:
        features = features + _OWN_FEATURES[tier]
        result.append({"tier": tier, "name": NAMES[tier], "price_egp": PRICES[tier],
                       "duration_days": SUBSCRIPTION_DAYS, "features": features,
                       "added_features": _OWN_FEATURES[tier]})
    return result


def rank(tier: str) -> int:
    return ORDER.index(tier)


async def active_subscriptions(db: AsyncSession, user_id: int) -> list[Subscription]:
    rows = await db.scalars(select(Subscription).where(
        Subscription.user_id == user_id, Subscription.status == "active", Subscription.ends_at > clock.now()
    ).order_by(Subscription.ends_at))
    return list(rows)


def highest_tier(subscriptions: list[Subscription]) -> str:
    return max((s.tier for s in subscriptions), key=rank, default="free")


def tier_source(subscriptions: list[Subscription]) -> str | None:
    """Where the effective tier comes from: "app", "crm" or None (free). A tie counts as paid in the app."""
    best = highest_tier(subscriptions)
    sources = {s.source for s in subscriptions if s.tier == best}
    return ("app" if "app" in sources else "crm") if sources else None


def tier_for_total(total: float) -> str | None:
    """The package an amount of delivered company orders is worth."""
    return max((t for t in ORDER[1:] if total >= PRICES[t]), key=rank, default=None)


def require_tier(minimum: str):
    async def dependency(user: User = Depends(current_user), db: AsyncSession = Depends(get_db)) -> str:
        tier = highest_tier(await active_subscriptions(db, user.id))
        if rank(tier) < rank(minimum):
            raise AppError(403, f"الميزة دي متاحة في باقة {NAMES[minimum]} أو أعلى. رقّي باقتك عشان تستخدمها.",
                           {"upgrade": {"required_tier": minimum, "current_tier": tier}})
        return tier

    return dependency
