from datetime import date

from fastapi import APIRouter, Depends
from sqlalchemy import delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from .. import clock, cycle, profiles, tiers
from ..calculators import caution_note
from ..deps import current_user, get_db, get_v2, lock_user
from ..errors import AppError
from ..models import ChatMessage, CycleProfile, PlanCheck, SupportRequest, User, WeeklyFollowup, WeightLog
from ..schemas import CycleIn, FollowupIn, PlanCheckIn, RequestIn, TextIn
from ..serializers import row_out
from ..tiers import require_tier

router = APIRouter(tags=["paid"])
pro = require_tier("pro")
plus = require_tier("plus")


@router.get("/plan/today")
async def plan_today(user: User = Depends(current_user), tier: str = Depends(pro),
                     db: AsyncSession = Depends(get_db), v2=Depends(get_v2)):
    day = clock.today()
    plan = await v2.active_plan(user.crm_cust_code, user.id) if user.crm_cust_code else {"items": [], "orders": []}
    checks = {c.item_key: c.checked_at for c in await db.scalars(
        select(PlanCheck).where(PlanCheck.user_id == user.id, PlanCheck.day == day))}
    items = [{**item, "checked": item["item_key"] in checks, "checked_at": checks.get(item["item_key"])}
             for item in plan.get("items", [])]
    return {"day": day, "items": items, "orders": plan.get("orders", [])}


@router.post("/plan/check")
async def plan_check(body: PlanCheckIn, user: User = Depends(current_user), tier: str = Depends(pro),
                     db: AsyncSession = Depends(get_db)):
    if body.day > clock.today():
        raise AppError(422, "ماينفعش تعلّم على يوم لسه ماجاش.")
    await db.commit()
    await lock_user(db, user.id)
    where = (PlanCheck.user_id == user.id, PlanCheck.day == body.day, PlanCheck.item_key == body.item_key)
    if not body.checked:
        await db.execute(delete(PlanCheck).where(*where))
    elif await db.scalar(select(PlanCheck.id).where(*where)) is None:
        db.add(PlanCheck(user_id=user.id, day=body.day, item_key=body.item_key))
    await db.commit()
    return body


FOLLOWUP_FIELDS = ("id", "weight_kg", "measurements_changed", "measurements", "notes", "created_at")


@router.post("/followups", status_code=201)
async def add_followup(body: FollowupIn, user: User = Depends(current_user), tier: str = Depends(pro),
                       db: AsyncSession = Depends(get_db)):
    now = clock.now()
    row = WeeklyFollowup(user_id=user.id, weight_kg=body.weight_kg, created_at=now, notes=body.notes,
                         measurements_changed=body.measurements_changed,
                         measurements=body.measurements.model_dump(exclude_none=True) if body.measurements else None)
    db.add_all([row, WeightLog(user_id=user.id, weight_kg=body.weight_kg, source="followup", logged_at=now)])
    await db.commit()
    return row_out(row, *FOLLOWUP_FIELDS)


@router.get("/followups")
async def list_followups(user: User = Depends(current_user), tier: str = Depends(pro),
                         db: AsyncSession = Depends(get_db)):
    rows = await db.scalars(select(WeeklyFollowup).where(WeeklyFollowup.user_id == user.id)
                            .order_by(WeeklyFollowup.id.desc()).limit(200))
    return [row_out(r, *FOLLOWUP_FIELDS) for r in rows]


async def female_profile(user: User = Depends(current_user), tier: str = Depends(pro),
                         db: AsyncSession = Depends(get_db)) -> dict:
    profile = await profiles.current_profile(db, user.id)
    if not profile or profile.data.get("gender") != "female":
        raise AppError(403, "متابعة الدورة متاحة للسيدات بس. راجع بياناتك الشخصية.")
    return profile.data


CYCLE_FIELDS = ("last_period_start", "cycle_length_days", "period_length_days", "updated_at")


@router.get("/cycle")
async def get_cycle(user: User = Depends(current_user), profile: dict = Depends(female_profile),
                    db: AsyncSession = Depends(get_db)):
    row = await db.get(CycleProfile, user.id)
    return row_out(row, *CYCLE_FIELDS) if row else None


@router.put("/cycle")
async def put_cycle(body: CycleIn, user: User = Depends(current_user), profile: dict = Depends(female_profile),
                    db: AsyncSession = Depends(get_db)):
    if body.last_period_start > clock.today():
        raise AppError(422, "تاريخ آخر دورة ماينفعش يكون في المستقبل.")
    await db.commit()
    await lock_user(db, user.id)
    row = await db.get(CycleProfile, user.id) or CycleProfile(user_id=user.id)
    for key, value in body.model_dump().items():
        setattr(row, key, value)
    row.updated_at = clock.now()
    db.add(row)
    await db.commit()
    return row_out(row, *CYCLE_FIELDS)


@router.get("/cycle/insight")
async def cycle_insight(user: User = Depends(current_user), profile: dict = Depends(female_profile),
                        db: AsyncSession = Depends(get_db)):
    row = await db.get(CycleProfile, user.id)
    if row is None:
        raise AppError(404, "سجّلي بيانات الدورة الأول.")
    result = cycle.insight(row.last_period_start, row.cycle_length_days, row.period_length_days, clock.today())
    result["caution_note"] = caution_note(**{k: profile.get(k) for k in
                                             ("pregnant", "breastfeeding", "diseases", "daily_medications")})
    return result


REQUEST_FIELDS = ("id", "kind", "body", "status", "staff_reply", "replied_at", "created_at")


@router.post("/requests", status_code=201)
async def add_request(body: RequestIn, user: User = Depends(current_user), tier: str = Depends(pro),
                      db: AsyncSession = Depends(get_db)):
    await db.commit()
    await lock_user(db, user.id)
    now = clock.now()
    limit = tiers.REQUEST_LIMITS.get(tier)
    if limit is not None:
        used = await db.scalar(select(func.count()).select_from(SupportRequest).where(
            SupportRequest.user_id == user.id, SupportRequest.created_at > now - tiers.REQUEST_LIMIT_WINDOW))
        if used >= limit:
            raise AppError(429, "تقدر تبعت طلب أو شكوى أو استفسار مرة واحدة كل ٧ أيام.")
    row = SupportRequest(user_id=user.id, kind=body.kind, body=body.body, created_at=now)
    db.add(row)
    await db.commit()
    return row_out(row, *REQUEST_FIELDS)


@router.get("/requests")
async def list_requests(user: User = Depends(current_user), tier: str = Depends(pro),
                        db: AsyncSession = Depends(get_db)):
    rows = await db.scalars(select(SupportRequest).where(SupportRequest.user_id == user.id)
                            .order_by(SupportRequest.id.desc()).limit(200))
    return [row_out(r, *REQUEST_FIELDS) for r in rows]


MESSAGE_FIELDS = ("id", "sender", "body", "created_at", "read_at")


@router.get("/chat/messages")
async def list_messages(after_id: int = 0, user: User = Depends(current_user), tier: str = Depends(plus),
                        db: AsyncSession = Depends(get_db)):
    query = select(ChatMessage).where(ChatMessage.user_id == user.id, ChatMessage.id > after_id)
    if after_id > 0:
        rows = list(await db.scalars(query.order_by(ChatMessage.id).limit(200)))
    else:  # first load: the latest messages
        rows = list(await db.scalars(query.order_by(ChatMessage.id.desc()).limit(200)))[::-1]
    result = [row_out(r, *MESSAGE_FIELDS) for r in rows]
    unread = [r.id for r in rows if r.sender == "staff" and r.read_at is None]
    if unread:
        await db.execute(update(ChatMessage).where(ChatMessage.id.in_(unread)).values(read_at=clock.now()))
        await db.commit()
    return result


@router.post("/chat/messages", status_code=201)
async def send_message(body: TextIn, user: User = Depends(current_user), tier: str = Depends(plus),
                       db: AsyncSession = Depends(get_db)):
    row = ChatMessage(user_id=user.id, sender="customer", body=body.body)
    db.add(row)
    await db.commit()
    return row_out(row, *MESSAGE_FIELDS)
