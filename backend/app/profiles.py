from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from .deps import lock_user
from .models import ProfileVersion


async def current_profile(db: AsyncSession, user_id: int) -> ProfileVersion | None:
    # Highest version wins, so a stale is_current flag can never surface old data.
    return await db.scalar(select(ProfileVersion).where(ProfileVersion.user_id == user_id)
                           .order_by(ProfileVersion.version.desc()).limit(1))


async def add_version(db: AsyncSession, user_id: int, data: dict, source: str = "app",
                      changed_by: int | None = None) -> ProfileVersion:
    """Append-only: profile data of older rows is never modified (only the is_current marker)."""
    await lock_user(db, user_id)
    previous = await current_profile(db, user_id)
    await db.execute(update(ProfileVersion)
                     .where(ProfileVersion.user_id == user_id, ProfileVersion.is_current.is_(True))
                     .values(is_current=False))
    row = ProfileVersion(user_id=user_id, version=(previous.version if previous else 0) + 1,
                         data=data, source=source, changed_by=changed_by, is_current=True)
    db.add(row)
    await db.flush()
    return row


async def revert_to(db: AsyncSession, user_id: int, version: int, changed_by: int | None = None,
                    source: str = "crm") -> ProfileVersion:
    old = await db.scalar(select(ProfileVersion).where(
        ProfileVersion.user_id == user_id, ProfileVersion.version == version))
    if old is None:
        raise LookupError(version)
    return await add_version(db, user_id, dict(old.data), source, changed_by)
