from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+asyncpg://clarident:clarident@localhost:5432/clarident"
    db_null_pool: bool = False

    jwt_secret: str = "local-dev-secret-not-for-production"
    jwt_algorithm: str = "HS256"
    access_token_ttl_minutes: int = 30
    refresh_token_ttl_days: int = 14

    mock_ai: bool = True
    vision_provider: Literal["openai", "gemini"] = "openai"
    openai_api_key: str = ""
    openai_vision_model: str = "gpt-4o-mini"
    openai_embedding_model: str = "text-embedding-3-small"
    gemini_api_key: str = ""
    gemini_vision_model: str = "gemini-1.5-flash"
    embedding_dim: int = 1536
    ai_timeout_seconds: float = 45.0

    max_upload_bytes: int = 8 * 1024 * 1024


@lru_cache
def get_settings() -> Settings:
    return Settings()
