"""Calculators and read-only content (free tier)."""
from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from .. import calculators, profiles, tiers
from ..deps import current_user, get_config, get_db
from ..errors import AppError
from ..models import Food, MealAlternative, User
from ..schemas import BmiIn, CautionIn, DailyCaloriesIn, FoodCaloriesIn, IdealWeightIn
from ..serializers import row_out

router = APIRouter(tags=["content"])
FOOD_FIELDS = ("id", "name_ar", "category", "serving_desc", "serving_grams", "calories", "protein_g",
               "carbs_g", "fat_g", "fiber_g")


async def _note(db: AsyncSession, user_id: int, body: CautionIn) -> str | None:
    """Caution applies if either the request or the saved profile has a health flag."""
    note = calculators.caution_note(**body.model_dump(include=set(CautionIn.model_fields)))
    profile = await profiles.current_profile(db, user_id)
    if note or not profile:
        return note
    return calculators.caution_note(**{k: profile.data.get(k) for k in CautionIn.model_fields})


@router.post("/calc/bmi")
async def calc_bmi(body: BmiIn, user: User = Depends(current_user), db: AsyncSession = Depends(get_db)):
    value = calculators.bmi(body.weight_kg, body.height_cm)
    return {"bmi": value, "category": calculators.bmi_category(value), "caution_note": await _note(db, user.id, body)}


@router.post("/calc/ideal-weight")
async def calc_ideal(body: IdealWeightIn, user: User = Depends(current_user), db: AsyncSession = Depends(get_db)):
    return {**calculators.ideal_weight(body.height_cm, body.gender), "caution_note": await _note(db, user.id, body)}


@router.post("/calc/daily-calories")
async def calc_daily(body: DailyCaloriesIn, user: User = Depends(current_user), db: AsyncSession = Depends(get_db)):
    result = calculators.daily_calories(body.age, body.gender, body.weight_kg, body.height_cm, body.activity_factor)
    return {**result, "caution_note": await _note(db, user.id, body)}


@router.post("/calc/food-calories")
async def calc_food(body: FoodCaloriesIn, user: User = Depends(current_user), db: AsyncSession = Depends(get_db)):
    ids = {i.food_id for i in body.items}
    foods = {f.id: row_out(f, *FOOD_FIELDS) for f in await db.scalars(
        select(Food).where(Food.id.in_(ids), Food.is_active.is_(True)))}
    if ids - set(foods):
        raise AppError(404, "في صنف مش موجود في دليل الأكل.")
    result = calculators.food_calories([(foods[i.food_id], i.grams) for i in body.items])
    return {**result, "caution_note": await _note(db, user.id, body)}


@router.get("/foods")
async def list_foods(q: str | None = None, category: str | None = None,
                     user: User = Depends(current_user), db: AsyncSession = Depends(get_db)):
    query = select(Food).where(Food.is_active.is_(True))
    if q:
        query = query.where(Food.name_ar.contains(q.strip(), autoescape=True))
    if category:
        query = query.where(Food.category == category)
    rows = await db.scalars(query.order_by(Food.category, Food.name_ar).limit(500))
    return [row_out(f, *FOOD_FIELDS) for f in rows]


@router.get("/meal-alternatives")
async def meal_alternatives(user: User = Depends(current_user), db: AsyncSession = Depends(get_db)):
    rows = await db.scalars(select(MealAlternative).where(MealAlternative.is_active.is_(True))
                            .order_by(MealAlternative.group_name_ar, MealAlternative.sort_order, MealAlternative.id))
    return [row_out(m, "id", "group_name_ar", "item_name_ar", "portion_desc", "calories", "sort_order")
            for m in rows]


@router.get("/app-config")
async def app_config(config=Depends(get_config)):
    """Public: what the app needs before sign-in."""
    base = config.app_public_url.rstrip("/")

    def legal_url(explicit: str, page: str) -> str | None:
        return explicit or (f"{base}/legal/{page}" if base else None)

    return {"tiers": tiers.tier_list(),
            "privacy_policy_url": legal_url(config.privacy_policy_url, "privacy"),
            "terms_url": legal_url(config.terms_url, "terms")}


@router.get("/tiers")
async def get_tiers():
    return tiers.tier_list()
