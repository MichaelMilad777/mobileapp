"""Mirror of sql_migrations/*.sql. Only app_* tables: CRM tables are never touched."""
from datetime import date, datetime

from sqlalchemy import (
    JSON, BigInteger, Boolean, Date, Enum, Float, Index, Integer, String, Text, UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from . import clock
from .db import Base, UTCDateTime

PK = BigInteger().with_variant(Integer, "sqlite")


def _pk():
    return mapped_column(PK, primary_key=True, autoincrement=True)


def _user_id(**kw):
    return mapped_column(BigInteger, nullable=False, **kw)


def _created():
    return mapped_column(UTCDateTime, default=lambda: clock.now(), nullable=False)


def _enum(*values):
    return Enum(*values, native_enum=True, create_constraint=False, length=32)


class User(Base):
    __tablename__ = "app_users"
    id: Mapped[int] = _pk()
    phone: Mapped[str] = mapped_column(String(20), unique=True)
    normalized_phone: Mapped[str] = mapped_column(String(11), unique=True)
    crm_cust_code: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = _created()
    last_login_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    is_blocked: Mapped[bool] = mapped_column(Boolean, default=False)
    is_deleted: Mapped[bool] = mapped_column(Boolean, default=False)  # anonymized (002 migration)
    crm_checked_at: Mapped[datetime | None] = mapped_column(UTCDateTime)  # last CRM orders check (003)


class OtpCode(Base):
    __tablename__ = "app_otp_codes"
    id: Mapped[int] = _pk()
    normalized_phone: Mapped[str] = mapped_column(String(11))
    code_hash: Mapped[str] = mapped_column(String(64))
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    consumed_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    created_at: Mapped[datetime] = _created()
    __table_args__ = (Index("ix_app_otp_phone", "normalized_phone", "created_at"),)


class RefreshToken(Base):
    __tablename__ = "app_refresh_tokens"
    id: Mapped[int] = _pk()
    user_id: Mapped[int] = _user_id(index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime)
    revoked_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    created_at: Mapped[datetime] = _created()


class ProfileVersion(Base):
    __tablename__ = "app_profile_versions"
    id: Mapped[int] = _pk()
    user_id: Mapped[int] = _user_id()
    version: Mapped[int] = mapped_column(Integer)
    data: Mapped[dict] = mapped_column(JSON)
    source: Mapped[str] = mapped_column(_enum("app", "crm"), default="app")
    changed_by: Mapped[int | None] = mapped_column(BigInteger)
    created_at: Mapped[datetime] = _created()
    is_current: Mapped[bool] = mapped_column(Boolean, default=True)
    __table_args__ = (UniqueConstraint("user_id", "version", name="uq_app_profile_version"),)


class Subscription(Base):
    __tablename__ = "app_subscriptions"
    id: Mapped[int] = _pk()
    user_id: Mapped[int] = _user_id(index=True)
    tier: Mapped[str] = mapped_column(String(16))
    crm_order_code: Mapped[str] = mapped_column(String(64), unique=True)
    status: Mapped[str] = mapped_column(
        _enum("awaiting_payment", "active", "expired", "cancelled"), default="awaiting_payment")
    payment_method: Mapped[str] = mapped_column(_enum("vodafone_cash", "instapay", "fawaterk", "crm"))
    # "crm": granted for delivered company orders (crm_entitlement.py), one row per user.
    source: Mapped[str] = mapped_column(_enum("app", "crm"), default="app")
    payment_url: Mapped[str] = mapped_column(Text)
    starts_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    ends_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    created_at: Mapped[datetime] = _created()
    __table_args__ = (Index("ix_app_sub_status_end", "status", "ends_at"),)


class WeightLog(Base):
    __tablename__ = "app_weight_logs"
    id: Mapped[int] = _pk()
    user_id: Mapped[int] = _user_id()
    weight_kg: Mapped[float] = mapped_column(Float)
    source: Mapped[str] = mapped_column(_enum("manual", "health", "followup"), default="manual")
    logged_at: Mapped[datetime] = _created()
    __table_args__ = (Index("ix_app_weight_user", "user_id", "logged_at"),)


class WaterLog(Base):
    __tablename__ = "app_water_logs"
    id: Mapped[int] = _pk()
    user_id: Mapped[int] = _user_id()
    day: Mapped[date] = mapped_column(Date)
    ml: Mapped[int] = mapped_column(Integer)
    __table_args__ = (Index("ix_app_water_user_day", "user_id", "day"),)


class StepLog(Base):
    __tablename__ = "app_step_logs"
    id: Mapped[int] = _pk()
    user_id: Mapped[int] = _user_id()
    day: Mapped[date] = mapped_column(Date)
    steps: Mapped[int] = mapped_column(Integer)
    source: Mapped[str] = mapped_column(String(32))
    __table_args__ = (UniqueConstraint("user_id", "day", "source", name="uq_app_steps"),)


class WeeklyFollowup(Base):
    __tablename__ = "app_weekly_followups"
    id: Mapped[int] = _pk()
    user_id: Mapped[int] = _user_id()
    weight_kg: Mapped[float] = mapped_column(Float)
    measurements_changed: Mapped[bool] = mapped_column(Boolean, default=False)
    measurements: Mapped[dict | None] = mapped_column(JSON)
    notes: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = _created()
    __table_args__ = (Index("ix_app_followup_user", "user_id", "created_at"),)


class CycleProfile(Base):
    __tablename__ = "app_cycle_profiles"
    user_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=False)
    last_period_start: Mapped[date] = mapped_column(Date)
    cycle_length_days: Mapped[int] = mapped_column(Integer)
    period_length_days: Mapped[int] = mapped_column(Integer)
    updated_at: Mapped[datetime] = _created()


class SupportRequest(Base):
    __tablename__ = "app_requests"
    id: Mapped[int] = _pk()
    user_id: Mapped[int] = _user_id()
    kind: Mapped[str] = mapped_column(_enum("request", "complaint", "inquiry"))
    body: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(_enum("open", "answered", "closed"), default="open")
    staff_reply: Mapped[str | None] = mapped_column(Text)
    replied_by: Mapped[int | None] = mapped_column(BigInteger)
    replied_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    created_at: Mapped[datetime] = _created()
    __table_args__ = (Index("ix_app_req_user", "user_id", "created_at"),)


class ChatMessage(Base):
    __tablename__ = "app_chat_messages"
    id: Mapped[int] = _pk()
    user_id: Mapped[int] = _user_id()
    sender: Mapped[str] = mapped_column(_enum("customer", "staff"))
    staff_user_id: Mapped[int | None] = mapped_column(BigInteger)
    body: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = _created()
    read_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    __table_args__ = (Index("ix_app_chat_user", "user_id", "id"),)


class PushToken(Base):
    __tablename__ = "app_push_tokens"
    id: Mapped[int] = _pk()
    user_id: Mapped[int] = _user_id(index=True)
    expo_token: Mapped[str] = mapped_column(String(191), unique=True)
    platform: Mapped[str] = mapped_column(String(16))
    created_at: Mapped[datetime] = _created()
    last_seen_at: Mapped[datetime] = _created()


class NotificationSent(Base):
    __tablename__ = "app_notifications_sent"
    id: Mapped[int] = _pk()
    user_id: Mapped[int] = _user_id()
    kind: Mapped[str] = mapped_column(String(64))
    ref: Mapped[str] = mapped_column(String(64))
    sent_at: Mapped[datetime] = _created()
    __table_args__ = (UniqueConstraint("user_id", "kind", "ref", name="uq_app_notif"),)


class Food(Base):
    __tablename__ = "app_foods"
    id: Mapped[int] = _pk()
    name_ar: Mapped[str] = mapped_column(String(191))
    category: Mapped[str] = mapped_column(String(100), index=True)
    serving_desc: Mapped[str | None] = mapped_column(String(191))
    serving_grams: Mapped[float | None] = mapped_column(Float)
    calories: Mapped[float] = mapped_column(Float)  # per serving_grams (per 100 g if empty)
    protein_g: Mapped[float] = mapped_column(Float, default=0)
    carbs_g: Mapped[float] = mapped_column(Float, default=0)
    fat_g: Mapped[float] = mapped_column(Float, default=0)
    fiber_g: Mapped[float] = mapped_column(Float, default=0)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    updated_at: Mapped[datetime] = _created()


class MealAlternative(Base):
    __tablename__ = "app_meal_alternatives"
    id: Mapped[int] = _pk()
    group_name_ar: Mapped[str] = mapped_column(String(100))
    item_name_ar: Mapped[str] = mapped_column(String(191))
    portion_desc: Mapped[str | None] = mapped_column(String(191))
    calories: Mapped[float | None] = mapped_column(Float)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class V2Event(Base):
    __tablename__ = "app_v2_events"
    id: Mapped[int] = _pk()
    event_id: Mapped[str] = mapped_column(String(128), unique=True)
    type: Mapped[str] = mapped_column(String(64))
    payload: Mapped[dict] = mapped_column(JSON)
    received_at: Mapped[datetime] = _created()


class PlanCheck(Base):
    __tablename__ = "app_plan_checks"
    id: Mapped[int] = _pk()
    user_id: Mapped[int] = _user_id()
    day: Mapped[date] = mapped_column(Date)
    item_key: Mapped[str] = mapped_column(String(100))
    checked_at: Mapped[datetime] = _created()
    __table_args__ = (UniqueConstraint("user_id", "day", "item_key", name="uq_app_plan_check"),)
