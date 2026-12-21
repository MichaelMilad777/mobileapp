from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from . import security
from .errors import AppError
from .models import User

bearer = HTTPBearer(auto_error=False)


async def get_db(request: Request):
    async with request.app.state.sessionmaker() as session:
        yield session


def get_v2(request: Request):
    return request.app.state.v2


def get_config(request: Request):
    return request.app.state.settings


async def current_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: AsyncSession = Depends(get_db),
) -> User:
    user_id = None
    if credentials:
        user_id = security.read_access_token(request.app.state.settings.jwt_secret, credentials.credentials)
    user = await db.get(User, user_id) if user_id else None
    if user is None or user.is_deleted:
        raise AppError(401, "سجّل الدخول من جديد.")
    if user.is_blocked:
        raise AppError(403, "الحساب ده موقوف. تواصل مع الدعم.")
    return user


async def lock_user(db: AsyncSession, user_id: int) -> None:
    """Serialize one user's check-then-write operations (no-op on SQLite)."""
    await db.execute(select(User.id).where(User.id == user_id).with_for_update())
