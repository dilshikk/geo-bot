"""Загрузка и валидация конфигурации из переменных окружения / .env."""

from __future__ import annotations

from functools import lru_cache

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    bot_token: SecretStr
    # Строка "123,456"; пусто — бот открыт всем (с учётом rate limit).
    allowed_user_ids_raw: str = Field(default="", alias="ALLOWED_USER_IDS")

    rate_limit_per_minute: int = Field(default=20, ge=1, le=600)
    # Сколько точек в минуту бот может прислать в одну группу.
    group_rate_limit_per_minute: int = Field(default=10, ge=1, le=600)
    http_timeout_seconds: float = Field(default=5.0, gt=0, le=30)
    http_max_bytes: int = Field(default=2_000_000, ge=10_000, le=20_000_000)
    max_input_length: int = Field(default=500, ge=10, le=4096)

    nominatim_url: str = "https://nominatim.openstreetmap.org/search"
    nominatim_user_agent: str = "geo-bot/0.1 (contact: change-me@example.com)"
    nominatim_language: str = "ru"

    log_level: str = "INFO"

    @field_validator("allowed_user_ids_raw")
    @classmethod
    def _validate_ids(cls, value: str) -> str:
        for part in _split_ids(value):
            if not part.lstrip("-").isdigit():
                raise ValueError(f"ALLOWED_USER_IDS: '{part}' не является числом")
        return value

    @field_validator("nominatim_url")
    @classmethod
    def _validate_nominatim_url(cls, value: str) -> str:
        if not value.startswith("https://"):
            raise ValueError("NOMINATIM_URL должен начинаться с https://")
        return value

    @field_validator("log_level")
    @classmethod
    def _validate_log_level(cls, value: str) -> str:
        level = value.upper()
        if level not in {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}:
            raise ValueError(f"LOG_LEVEL: недопустимое значение '{value}'")
        return level

    @property
    def allowed_user_ids(self) -> frozenset[int]:
        return frozenset(int(part) for part in _split_ids(self.allowed_user_ids_raw))


def _split_ids(value: str) -> list[str]:
    return [part.strip() for part in value.split(",") if part.strip()]


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]  # значения берутся из окружения
