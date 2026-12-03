"""Ilova sozlamalari. Qiymatlar `.env` fayl yoki muhit o'zgaruvchilaridan o'qiladi."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]
ROOT_DIR = BACKEND_DIR.parent

DEFAULT_SECRET_KEY = "change-me-in-production-openssl-rand-hex-32"


class Settings(BaseSettings):
    """Barcha sozlamalar bitta joyda."""

    model_config = SettingsConfigDict(
        env_file=(ROOT_DIR / ".env", BACKEND_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Korxon"
    app_version: str = "0.1.0"
    environment: Literal["development", "test", "production"] = "development"

    secret_key: str = DEFAULT_SECRET_KEY
    access_token_expire_minutes: int = 15
    refresh_token_expire_days: int = 7
    cookie_secure: bool = False

    database_url: str = "postgresql+asyncpg://korxon:korxon@localhost:5432/korxon"
    cors_origins: list[str] = ["http://localhost:5173"]
    public_url: str = "http://localhost:5173"
    default_language: Literal["uz", "ru"] = "uz"
    demo_mode: bool = False

    # Birinchi ishga tushirishda `seed` buyrug'i shu ma'lumotlar bilan super admin yaratadi
    admin_email: str = ""
    admin_password: str = ""

    telegram_bot_token: str = ""
    telegram_bot_username: str = ""

    import_max_rows: int = 5000
    import_max_file_mb: int = 10

    # Biriktirilgan fayllar (vazifa, e'lon, ariza) shu papkada saqlanadi. Zaxira nusxaga kiradi.
    storage_dir: str = "storage"
    upload_max_file_mb: int = 15  # nginx'dagi client_max_body_size (20m) dan kichik bo'lsin

    # Email bildirishnomalari (SMTP). SMTP_HOST bo'sh bo'lsa — email yuborilmaydi.
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_security: Literal["starttls", "ssl", "none"] = "starttls"
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from: str = ""  # masalan: portal@example.com

    @model_validator(mode="after")
    def _check_production(self) -> "Settings":
        if self.environment == "production" and self.secret_key == DEFAULT_SECRET_KEY:
            raise ValueError("Production muhitida SECRET_KEY o'zgartirilishi shart")
        return self

    @property
    def email_enabled(self) -> bool:
        """SMTP sozlanganmi."""
        return bool(self.smtp_host and self.smtp_from)

    @property
    def telegram_enabled(self) -> bool:
        """Telegram bot sozlanganmi."""
        return bool(self.telegram_bot_token)


@lru_cache
def get_settings() -> Settings:
    """Sozlamalarni bir marta o'qib, keshlaydi."""
    return Settings()


settings = get_settings()
