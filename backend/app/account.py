"""Account deletion. Only app_* tables; CRM data is never touched."""
from sqlalchemy import delete, update
from sqlalchemy.ext.asyncio import AsyncSession

from .deps import lock_user
from .models import (ChatMessage, CycleProfile, NotificationSent, OtpCode, PlanCheck, ProfileVersion, PushToken,
                     RefreshToken, StepLog, Subscription, SupportRequest, User, WaterLog, WeeklyFollowup, WeightLog)

# Every table holding rows keyed by user_id, except app_subscriptions (financial history).
PERSONAL_TABLES = (ProfileVersion, WeightLog, WaterLog, StepLog, WeeklyFollowup, CycleProfile, PlanCheck,
                   ChatMessage, SupportRequest, PushToken, RefreshToken, NotificationSent)


async def delete_account(db: AsyncSession, user: User) -> None:
    """Delete personal data and anonymize the user. The caller commits."""
    await lock_user(db, user.id)
    for model in PERSONAL_TABLES:
        await db.execute(delete(model).where(model.user_id == user.id))
    await db.execute(delete(OtpCode).where(OtpCode.normalized_phone == user.normalized_phone))
    # The payment link is a bearer URL to the customer's payment page: drop it, keep the record.
    await db.execute(update(Subscription).where(Subscription.user_id == user.id).values(payment_url=""))
    # A package granted for company orders ends with the account; a new sign-up is checked again.
    await db.execute(update(Subscription).where(Subscription.user_id == user.id, Subscription.source == "crm")
                     .values(status="expired"))
    # The phone columns are NOT NULL UNIQUE: use per-user placeholders that no real number can match.
    user.phone = f"deleted-{user.id}"
    user.normalized_phone = f"d{user.id}"
    user.crm_cust_code = None
    user.last_login_at = None
    user.is_deleted = True
