from datetime import date, datetime, time, timedelta

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from .. import calculators, clock, profiles
from ..deps import current_user, get_db, lock_user
from ..errors import AppError
from ..models import StepLog, User, WaterLog, WeightLog
from ..schemas import StepsIn, WaterIn, WeightIn
from ..serializers import row_out

router = APIRouter(prefix="/tracking", tags=["tracking"])


def _weight(row: WeightLog) -> dict:
    return row_out(row, "id", "weight_kg", "source", "logged_at")


@router.post("/weight", status_code=201)
async def add_weight(body: WeightIn, user: User = Depends(current_user), db: AsyncSession = Depends(get_db)):
    logged = body.logged_at or clock.now()
    if logged.tzinfo is None:
        logged = logged.replace(tzinfo=clock.CAIRO)
    if logged > clock.now() + timedelta(minutes=5):
        raise AppError(422, "تاريخ الوزن ماينفعش يكون في المستقبل.")
    row = WeightLog(user_id=user.id, weight_kg=body.weight_kg, source=body.source, logged_at=logged)
    db.add(row)
    await db.commit()
    return _weight(row)


@router.get("/weight")
async def list_weight(from_: date | None = Query(None, alias="from"), to: date | None = None,
                      user: User = Depends(current_user), db: AsyncSession = Depends(get_db)):
    query = select(WeightLog).where(WeightLog.user_id == user.id)
    if from_:
        query = query.where(WeightLog.logged_at >= datetime.combine(from_, time.min, clock.CAIRO))
    if to:
        query = query.where(WeightLog.logged_at < datetime.combine(to + timedelta(days=1), time.min, clock.CAIRO))
    rows = await db.scalars(query.order_by(WeightLog.logged_at.desc()).limit(1000))
    return [_weight(r) for r in rows][::-1]


async def _water(db: AsyncSession, user_id: int) -> dict:
    day = clock.today()
    total = await db.scalar(select(func.coalesce(func.sum(WaterLog.ml), 0)).where(
        WaterLog.user_id == user_id, WaterLog.day == day))
    return {"day": day, "ml": int(total)}


@router.post("/water", status_code=201)
async def add_water(body: WaterIn, user: User = Depends(current_user), db: AsyncSession = Depends(get_db)):
    db.add(WaterLog(user_id=user.id, day=clock.today(), ml=body.ml))
    await db.commit()
    return await _water(db, user.id)


@router.get("/water/today")
async def water_today(user: User = Depends(current_user), db: AsyncSession = Depends(get_db)):
    return await _water(db, user.id)


@router.post("/steps/sync")
async def sync_steps(body: StepsIn, user: User = Depends(current_user), db: AsyncSession = Depends(get_db)):
    await db.commit()
    await lock_user(db, user.id)
    incoming = {d.day: d.steps for d in body.days}
    existing = {r.day: r for r in await db.scalars(select(StepLog).where(
        StepLog.user_id == user.id, StepLog.source == body.source, StepLog.day.in_(incoming)))}
    for day, steps in incoming.items():
        if day in existing:
            existing[day].steps = steps
        else:
            db.add(StepLog(user_id=user.id, day=day, steps=steps, source=body.source))
    await db.commit()
    return {"synced": len(incoming)}


@router.get("/summary")
async def summary(user: User = Depends(current_user), db: AsyncSession = Depends(get_db)):
    today = clock.today()
    # Several sources may count the same walk, so take the highest rather than the sum.
    steps = await db.scalar(select(func.max(StepLog.steps)).where(StepLog.user_id == user.id, StepLog.day == today))
    water = await _water(db, user.id)
    last = await db.scalar(select(WeightLog).where(WeightLog.user_id == user.id)
                           .order_by(WeightLog.logged_at.desc()).limit(1))
    since = clock.now() - timedelta(weeks=12)
    rows = await db.scalars(select(WeightLog).where(WeightLog.user_id == user.id, WeightLog.logged_at >= since)
                            .order_by(WeightLog.logged_at))
    weekly: dict[date, float] = {}
    for row in rows:  # last reading of each week; Egyptian weeks start on Saturday
        day = clock.cairo_date(row.logged_at)
        weekly[day - timedelta(days=(day.weekday() - 5) % 7)] = row.weight_kg
    profile = await profiles.current_profile(db, user.id)
    data = profile.data if profile else {}
    weight = last.weight_kg if last else data.get("weight_kg")
    bmi = calculators.bmi(weight, data["height_cm"]) if weight and data.get("height_cm") else None
    return {"water_today_ml": water["ml"], "steps_today": steps or 0,
            "last_weight": _weight(last) if last else None,
            "weekly_weights": [{"week_start": k, "weight_kg": v} for k, v in weekly.items()],
            "bmi": bmi, "bmi_category": calculators.bmi_category(bmi) if bmi else None}
