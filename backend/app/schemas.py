from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

Gender = Literal["male", "female"]
Tier = Literal["free", "pro", "plus", "vip"]


class PhoneIn(BaseModel):
    phone: str = Field(max_length=30)


class OtpVerifyIn(PhoneIn):
    code: str = Field(max_length=10)
    purpose: Literal["login", "delete_account"] = "login"


class RefreshIn(BaseModel):
    refresh_token: str = Field(max_length=200)


class LogoutIn(RefreshIn):
    expo_token: str | None = Field(None, max_length=191)


class ProfileIn(BaseModel):
    age: int = Field(ge=18, le=100)
    gender: Gender
    weight_kg: float = Field(ge=25, le=400)
    height_cm: float = Field(ge=100, le=250)
    marital_status: str = Field(min_length=1, max_length=40)
    pregnant: bool = False
    pregnancy_month: int | None = Field(None, ge=1, le=9)
    breastfeeding: bool = False
    breastfeeding_months: int | None = Field(None, ge=0, le=60)
    diseases: str = Field("", max_length=2000)
    daily_medications: str = Field("", max_length=2000)
    governorate_id: int | None = None
    area_id: int | None = None
    address: str = Field("", max_length=500)
    health_consent: bool = False

    @model_validator(mode="after")
    def _consistent(self):
        if self.gender == "male":
            self.pregnant = self.breastfeeding = False
        if not self.pregnant:
            self.pregnancy_month = None
        elif self.pregnancy_month is None:
            raise ValueError("pregnancy_month required")
        if not self.breastfeeding:
            self.breastfeeding_months = None
        elif self.breastfeeding_months is None:
            raise ValueError("breastfeeding_months required")
        return self


class WeightIn(BaseModel):
    weight_kg: float = Field(ge=25, le=400)
    source: Literal["manual", "health"] = "manual"
    logged_at: datetime | None = None


class WaterIn(BaseModel):
    ml: int = Field(gt=0, le=3000)


class StepDay(BaseModel):
    day: date
    steps: int = Field(ge=0, le=200_000)


class StepsIn(BaseModel):
    days: list[StepDay] = Field(min_length=1, max_length=92)
    source: str = Field(min_length=1, max_length=32)


class CautionIn(BaseModel):
    pregnant: bool = False
    breastfeeding: bool = False
    diseases: str = ""
    daily_medications: str = ""


class BmiIn(CautionIn):
    weight_kg: float = Field(ge=25, le=400)
    height_cm: float = Field(ge=100, le=250)


class IdealWeightIn(CautionIn):
    height_cm: float = Field(ge=100, le=250)
    gender: Gender


class DailyCaloriesIn(BmiIn):
    age: int = Field(ge=18, le=100)
    gender: Gender
    activity_factor: float

    @field_validator("activity_factor")
    @classmethod
    def _known(cls, value: float) -> float:
        if value not in (1.2, 1.375, 1.55, 1.725, 1.9):
            raise ValueError("unknown activity factor")
        return value


class FoodItemIn(BaseModel):
    food_id: int
    grams: float = Field(gt=0, le=5000)


class FoodCaloriesIn(CautionIn):
    items: list[FoodItemIn] = Field(min_length=1, max_length=50)


class PlanCheckIn(BaseModel):
    day: date
    item_key: str = Field(min_length=1, max_length=100)
    checked: bool


class Measurements(BaseModel):
    waist_cm: float | None = Field(None, gt=0, le=300)
    hips_cm: float | None = Field(None, gt=0, le=300)
    chest_cm: float | None = Field(None, gt=0, le=300)
    arm_cm: float | None = Field(None, gt=0, le=150)
    thigh_cm: float | None = Field(None, gt=0, le=200)


class FollowupIn(BaseModel):
    weight_kg: float = Field(ge=25, le=400)
    measurements_changed: bool = False
    measurements: Measurements | None = None
    notes: str | None = Field(None, max_length=2000)


class CycleIn(BaseModel):
    last_period_start: date
    cycle_length_days: int = Field(ge=20, le=45)
    period_length_days: int = Field(ge=1, le=10)


class TextIn(BaseModel):
    body: str = Field(min_length=1, max_length=2000)

    @field_validator("body")
    @classmethod
    def _not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("empty")
        return value.strip()


class RequestIn(TextIn):
    kind: Literal["request", "complaint", "inquiry"]


class CheckoutIn(BaseModel):
    tier: Literal["pro", "plus", "vip"]
    payment_method: Literal["vodafone_cash", "instapay", "fawaterk"]


class PushRegisterIn(BaseModel):
    expo_token: str = Field(min_length=10, max_length=191)
    platform: Literal["ios", "android"]


class V2EventIn(BaseModel):
    event_id: str = Field(min_length=1, max_length=128)
    type: str = Field(min_length=1, max_length=64)
    data: dict
