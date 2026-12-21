"""Expo push sender. Payloads carry generic text only: no health data."""
import logging

import httpx
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from .models import PushToken

log = logging.getLogger("app.push")
EXPO_URL = "https://exp.host/--/api/v2/push/send"


class LogPusher:
    async def send(self, db: AsyncSession, user_id: int, title: str, body: str, data: dict | None = None):
        log.info("push (not sent) user=%s title=%s", user_id, title)


class ExpoPusher:
    async def send(self, db: AsyncSession, user_id: int, title: str, body: str, data: dict | None = None):
        """Best effort: never raises. Call after the business transaction has been committed."""
        try:
            tokens = list(await db.scalars(select(PushToken.expo_token).where(PushToken.user_id == user_id)))
            for start in range(0, len(tokens), 100):
                batch = tokens[start:start + 100]
                async with httpx.AsyncClient(timeout=10) as http:
                    response = await http.post(EXPO_URL, json=[
                        {"to": t, "title": title, "body": body, "data": data or {}, "sound": "default"}
                        for t in batch])
                response.raise_for_status()
                dead = [t for t, ticket in zip(batch, response.json().get("data", []))
                        if (ticket.get("details") or {}).get("error") == "DeviceNotRegistered"]
                if dead:
                    await db.execute(delete(PushToken).where(PushToken.expo_token.in_(dead)))
                    await db.commit()
        except Exception:
            log.exception("push failed user=%s", user_id)


def make_pusher(enabled: bool):
    return ExpoPusher() if enabled else LogPusher()
