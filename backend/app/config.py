"""Application configuration — all settings loaded from environment variables.

The app refuses to boot if any REQUIRED variable is missing.
"""

from __future__ import annotations

from typing import Literal

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ---------- Application ----------
    APP_ENV: Literal["development", "staging", "production"] = "development"
    APP_HOST: str = "0.0.0.0"
    APP_PORT: int = 8000
    LOG_LEVEL: str = "INFO"

    # ---------- MongoDB (REQUIRED) ----------
    MONGO_URI: str
    MONGO_DB_NAME: str

    # ---------- JWT (REQUIRED) ----------
    JWT_SECRET: str
    JWT_ALGORITHM: str = "HS256"
    JWT_ACCESS_TOKEN_TTL_SECONDS: int = 86400
    JWT_ISSUER: str = "book-tutor-v1"
    JWT_AUDIENCE: str = "book-tutor-clients"

    # ---------- Anthropic (REQUIRED) ----------
    ANTHROPIC_API_KEY: str
    ANTHROPIC_MODEL: str
    ANTHROPIC_MAX_OUTPUT_TOKENS: int = 1500

    # ---------- AI call behaviour ----------
    AI_REQUEST_TIMEOUT_SECONDS: int = 60
    AI_MAX_RETRIES: int = 3

    # ---------- Upload / storage ----------
    MAX_UPLOAD_BYTES: int = 52428800  # 50 MB
    STORAGE_BACKEND: Literal["local", "s3"] = "local"
    STORAGE_LOCAL_DIR: str = "./uploads"

    # ---------- Context assembly ----------
    MAX_CONVERSATION_PAIRS: int = 40
    CONTEXT_TOKEN_WARN_THRESHOLD: int = 180000
    CONTEXT_TOKEN_HARD_LIMIT: int = 195000
    RECAP_THRESHOLD_HOURS: int = 24

    # ---------- Ingestion ----------
    MAX_WORDS_PER_MODULE: int = 5000
    LANGGRAPH_CHECKPOINT_COLLECTION: str = "langgraph_checkpoints"

    # ---------- Race condition ----------
    NOTES_RACE_TIMEOUT_SECONDS: int = 5

    # ---------- CORS (REQUIRED) ----------
    CORS_ALLOWED_ORIGINS: str

    @field_validator("JWT_SECRET")
    @classmethod
    def validate_jwt_secret(cls, v: str) -> str:
        if len(v) < 32:
            raise ValueError("JWT_SECRET must be at least 32 characters long")
        return v

    @model_validator(mode="after")
    def validate_required_fields(self) -> "Settings":
        required = {
            "MONGO_URI": self.MONGO_URI,
            "MONGO_DB_NAME": self.MONGO_DB_NAME,
            "JWT_SECRET": self.JWT_SECRET,
            "ANTHROPIC_API_KEY": self.ANTHROPIC_API_KEY,
            "ANTHROPIC_MODEL": self.ANTHROPIC_MODEL,
            "CORS_ALLOWED_ORIGINS": self.CORS_ALLOWED_ORIGINS,
        }
        missing = [k for k, v in required.items() if not v]
        if missing:
            raise ValueError(f"Missing required environment variables: {', '.join(missing)}")
        return self

    @property
    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.CORS_ALLOWED_ORIGINS.split(",") if o.strip()]


def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]


settings: Settings = get_settings()
