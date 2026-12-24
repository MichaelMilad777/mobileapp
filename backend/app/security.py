import hashlib
import hmac
import secrets
from datetime import timedelta

import jwt

from . import clock

ACCESS_TTL = timedelta(minutes=30)
REFRESH_TTL = timedelta(days=60)
REFRESH_GRACE = timedelta(minutes=1)  # a replaced refresh token still works: the reply may have been lost
DELETE_TTL = timedelta(minutes=10)


def new_otp() -> str:
    return f"{secrets.randbelow(1_000_000):06d}"


def hash_otp(secret: str, phone: str, code: str) -> str:
    # Keyed: a 6-digit code under a plain hash is trivially brute-forced from a DB leak.
    return hmac.new(secret.encode(), f"{phone}:{code}".encode(), hashlib.sha256).hexdigest()


def new_refresh_token() -> str:
    return secrets.token_urlsafe(48)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _create_token(secret: str, user_id: int, typ: str, ttl: timedelta) -> str:
    issued = clock.now()
    return jwt.encode({"sub": str(user_id), "typ": typ, "iat": issued, "exp": issued + ttl},
                      secret, algorithm="HS256")


def _read_token(secret: str, token: str, typ: str) -> int | None:
    try:
        # Expiry is checked against app.clock (the single time source), not inside PyJWT.
        claims = jwt.decode(token, secret, algorithms=["HS256"],
                            options={"require": ["exp", "sub"], "verify_exp": False, "verify_iat": False})
        if claims.get("typ") != typ or claims["exp"] <= clock.now().timestamp():
            return None
        return int(claims["sub"])
    except (jwt.PyJWTError, ValueError, TypeError):
        return None


def create_access_token(secret: str, user_id: int) -> str:
    return _create_token(secret, user_id, "access", ACCESS_TTL)


def read_access_token(secret: str, token: str) -> int | None:
    return _read_token(secret, token, "access")


def create_delete_token(secret: str, user_id: int) -> str:
    """Proof of a fresh OTP, accepted only by DELETE /me."""
    return _create_token(secret, user_id, "delete_account", DELETE_TTL)


def read_delete_token(secret: str, token: str) -> int | None:
    return _read_token(secret, token, "delete_account")


def same_secret(given: str, expected: str) -> bool:
    return bool(expected) and hmac.compare_digest(given.encode(), expected.encode())
