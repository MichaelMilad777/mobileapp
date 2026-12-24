import logging
from datetime import timedelta

from fastapi import APIRouter, Depends, Response
from sqlalchemy import delete, func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from .. import clock, crm_entitlement, security
from ..deps import get_config, get_db, get_v2
from ..errors import AppError
from ..models import OtpCode, PushToken, RefreshToken, User
from ..phones import normalize_phone, normalize_review_phone, to_e164
from ..schemas import LogoutIn, OtpVerifyIn, PhoneIn, RefreshIn
from ..serializers import user_out
from ..v2_client import V2Error

router = APIRouter(prefix="/auth", tags=["auth"])
log = logging.getLogger("app.auth")

OTP_TTL = timedelta(minutes=5)
OTP_WINDOW = timedelta(minutes=15)
OTP_MAX_SENDS = 3
OTP_MAX_ATTEMPTS = 5


def _phone(raw: str, config) -> str:
    phone = normalize_phone(raw)
    if phone is None:
        made_up = normalize_review_phone(raw)
        if made_up is not None and config.is_review_login(made_up):
            return made_up
    if phone is None:
        raise AppError(422, "رقم الموبايل غير صحيح. اكتب رقم مصري زي 01012345678.")
    return phone


@router.post("/otp/request", status_code=204)
async def request_otp(body: PhoneIn, db: AsyncSession = Depends(get_db), v2=Depends(get_v2),
                      config=Depends(get_config)):
    phone = _phone(body.phone, config)
    now = clock.now()
    review = config.is_review_login(phone)
    # The review code goes through the same storage, expiry, attempt and send limits as a real one.
    code = config.review_otp if review else security.new_otp()
    row = OtpCode(normalized_phone=phone, code_hash=security.hash_otp(config.jwt_secret, phone, code),
                  expires_at=now + OTP_TTL, created_at=now)
    # Insert first, then count: concurrent requests cannot slip past the limit.
    db.add(row)
    await db.commit()
    sends = await db.scalar(select(func.count()).select_from(OtpCode).where(
        OtpCode.normalized_phone == phone, OtpCode.created_at > now - OTP_WINDOW))
    if sends > OTP_MAX_SENDS:
        await db.execute(delete(OtpCode).where(OtpCode.id == row.id))
        await db.commit()
        raise AppError(429, "طلبت الكود كتير. استنى ربع ساعة وحاول تاني.")
    if review:
        log.warning("store review login: code requested for %s, nothing sent", phone)
    elif config.otp_dev_echo:
        log.warning("OTP_DEV_ECHO code for %s: %s", phone, code)
    else:
        try:
            await v2.send_otp(phone, code)
        except V2Error:
            await db.execute(delete(OtpCode).where(OtpCode.id == row.id))
            await db.commit()
            raise
    return Response(status_code=204)


async def _issue_tokens(db: AsyncSession, secret: str, user_id: int) -> dict:
    refresh = security.new_refresh_token()
    db.add(RefreshToken(user_id=user_id, token_hash=security.hash_token(refresh),
                        expires_at=clock.now() + security.REFRESH_TTL))
    return {"access_token": security.create_access_token(secret, user_id), "refresh_token": refresh,
            "token_type": "bearer"}


@router.post("/otp/verify")
async def verify_otp(body: OtpVerifyIn, db: AsyncSession = Depends(get_db), config=Depends(get_config),
                     v2=Depends(get_v2)):
    phone = _phone(body.phone, config)
    now = clock.now()
    wrong = AppError(400, "الكود غير صحيح أو انتهت صلاحيته.")
    row = await db.scalar(select(OtpCode).where(OtpCode.normalized_phone == phone)
                          .order_by(OtpCode.id.desc()).limit(1))
    if row is None or row.consumed_at is not None or row.expires_at <= now:
        raise wrong
    # Count the attempt atomically before comparing.
    counted = await db.execute(update(OtpCode).where(
        OtpCode.id == row.id, OtpCode.attempts < OTP_MAX_ATTEMPTS, OtpCode.consumed_at.is_(None)
    ).values(attempts=OtpCode.attempts + 1))
    await db.commit()
    if counted.rowcount != 1:
        raise AppError(429, "محاولات كتير غلط. اطلب كود جديد.")
    if not security.same_secret(security.hash_otp(config.jwt_secret, phone, body.code.strip()), row.code_hash):
        if config.is_review_login(phone):
            log.warning("store review login: wrong code for %s", phone)
        raise wrong
    consumed = await db.execute(update(OtpCode).where(OtpCode.id == row.id, OtpCode.consumed_at.is_(None))
                                .values(consumed_at=now))
    if consumed.rowcount != 1:
        raise wrong
    if config.is_review_login(phone):
        log.warning("store review login: code accepted for %s (%s)", phone, body.purpose or "login")

    user = await db.scalar(select(User).where(User.normalized_phone == phone))
    if body.purpose == "delete_account":
        await db.commit()  # the code is used up either way
        if user is None:
            raise AppError(404, "مفيش حساب بالرقم ده.")
        if user.is_blocked:
            raise AppError(403, "الحساب ده موقوف. تواصل مع الدعم.")
        return {"delete_token": security.create_delete_token(config.jwt_secret, user.id),
                "expires_in": int(security.DELETE_TTL.total_seconds())}
    is_new = user is None
    if is_new:
        user = User(phone=to_e164(phone), normalized_phone=phone)
        db.add(user)
        try:
            await db.flush()
        except IntegrityError:
            raise AppError(409, "حاول تسجّل الدخول تاني.")
    if user.is_blocked:
        raise AppError(403, "الحساب ده موقوف. تواصل مع الدعم.")
    user.last_login_at = now
    tokens = await _issue_tokens(db, config.jwt_secret, user.id)
    await db.commit()
    result = {**tokens, "user": user_out(user), "is_new": is_new}
    await crm_entitlement.sync(db, v2, user, force=True)
    return result


@router.post("/refresh")
async def refresh(body: RefreshIn, db: AsyncSession = Depends(get_db), config=Depends(get_config)):
    invalid = AppError(401, "سجّل الدخول من جديد.")
    row = await db.scalar(select(RefreshToken).where(
        RefreshToken.token_hash == security.hash_token(body.refresh_token)))
    now = clock.now()
    if row is None or row.expires_at <= now:
        raise invalid
    # The first use starts the grace period; later uses do not extend it.
    await db.execute(update(RefreshToken).where(
        RefreshToken.id == row.id, RefreshToken.revoked_at.is_(None)).values(revoked_at=now))
    usable = await db.scalar(select(RefreshToken.id).where(
        RefreshToken.id == row.id, RefreshToken.expires_at > now,
        RefreshToken.revoked_at > now - security.REFRESH_GRACE).with_for_update())  # latest row, not the snapshot
    if usable is None:
        raise invalid
    user = await db.get(User, row.user_id)
    if user is None or user.is_blocked:
        raise invalid
    tokens = await _issue_tokens(db, config.jwt_secret, user.id)
    await db.commit()
    return tokens


@router.post("/logout", status_code=204)
async def logout(body: LogoutIn, db: AsyncSession = Depends(get_db)):
    row = await db.scalar(select(RefreshToken).where(
        RefreshToken.token_hash == security.hash_token(body.refresh_token), RefreshToken.revoked_at.is_(None)))
    if row:
        row.revoked_at = row.expires_at = clock.now()  # expired too: no grace period after a logout
        if body.expo_token:  # stop pushes to a signed-out device
            await db.execute(delete(PushToken).where(
                PushToken.user_id == row.user_id, PushToken.expo_token == body.expo_token))
        await db.commit()
    return Response(status_code=204)
