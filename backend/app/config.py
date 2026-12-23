from functools import lru_cache

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from .phones import normalize_review_phone


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", env_ignore_empty=True)

    database_url: str = "sqlite+aiosqlite:///./dev.db"
    jwt_secret: str
    v2_base_url: str = "http://127.0.0.1:8000"
    v2_base_urls: str = ""  # comma-separated; when set, replaces v2_base_url
    v2_service_token: str = ""
    v2_webhook_token: str = ""
    public_pay_base_url: str = ""  # fallback only: v2 sends absolute payment URLs
    app_public_url: str = ""  # public origin of this server; builds the default legal page links
    privacy_policy_url: str = ""
    terms_url: str = ""
    v2_fake: bool = False
    otp_dev_echo: bool = False
    push_enabled: bool | None = None
    # App store reviewers cannot receive WhatsApp codes: this one phone signs in with this fixed
    # code and nothing is sent. Both empty (the default) or either one empty = disabled.
    review_phone: str = ""
    review_otp: str = ""

    @field_validator("jwt_secret")
    @classmethod
    def _strong_secret(cls, value: str) -> str:
        if len(value) < 32:
            raise ValueError("JWT_SECRET must be at least 32 characters")
        return value

    @field_validator("review_phone")
    @classmethod
    def _review_phone(cls, value: str) -> str:
        if not value.strip():
            return ""
        phone = normalize_review_phone(value)
        if phone is None:
            raise ValueError("REVIEW_PHONE must be a made-up 11-digit number starting 013, 014 or 016 to 019")
        return phone

    @field_validator("review_otp")
    @classmethod
    def _review_otp(cls, value: str) -> str:
        value = value.strip()
        if value and not (len(value) == 6 and value.isascii() and value.isdigit()):
            raise ValueError("REVIEW_OTP must be exactly 6 digits")
        return value

    def is_review_login(self, phone: str) -> bool:
        """``phone`` is normalized (01XXXXXXXXX)."""
        return bool(self.review_phone and self.review_otp) and phone == self.review_phone

    @property
    def v2_urls(self) -> list[str]:
        """v2 instances in the order they are tried."""
        for raw in (self.v2_base_urls, self.v2_base_url):
            urls = [u.strip().rstrip("/") for u in raw.split(",") if u.strip()]
            if urls:
                return list(dict.fromkeys(urls))
        return ["http://127.0.0.1:8000"]

    @property
    def send_push(self) -> bool:
        return (not self.v2_fake) if self.push_enabled is None else self.push_enabled


@lru_cache
def get_settings() -> Settings:
    return Settings()
