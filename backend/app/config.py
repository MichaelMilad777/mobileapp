from functools import lru_cache

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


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

    @field_validator("jwt_secret")
    @classmethod
    def _strong_secret(cls, value: str) -> str:
        if len(value) < 32:
            raise ValueError("JWT_SECRET must be at least 32 characters")
        return value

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
