"""
Configuration centralisée - Pydantic Settings pour CHARIOW AI MANAGER.
"""
from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    """Configuration de l'application."""

    APP_NAME: str = "CHARIOW AI MANAGER"
    APP_VERSION: str = "3.1.0-ULTIMATE"
    DEBUG: bool = False
    ENVIRONMENT: str = "development"

    API_HOST: str = "0.0.0.0"
    API_PORT: int = 8000
    API_V1_PREFIX: str = "/api/v1"

    DATABASE_URL: str = "sqlite:///./data/chariow.db"
    DATABASE_POOL_SIZE: int = 5
    DATABASE_MAX_OVERFLOW: int = 10

    LOG_LEVEL: str = "INFO"
    LOG_FORMAT: str = "json"
    LOG_FILE: Optional[str] = "logs/chariow.log"

    MEMORY_SHORT_TERM_TTL: int = 3600
    VECTOR_STORE_PATH: str = "./data/vector_store"

    DEFAULT_LLM_MODEL: str = "gpt-4o"
    FALLBACK_LLM_MODEL: str = "claude-3-sonnet-20240229"
    OPENAI_API_KEY: Optional[str] = None
    ANTHROPIC_API_KEY: Optional[str] = None
    LLM_TEMPERATURE: float = 0.7
    LLM_MAX_TOKENS: int = 2000
    CACHE_TTL: int = 3600

    CHARIOW_API_BASE: str = "https://api.chariow.com/v1"
    CHARIOW_API_KEY: Optional[str] = None
    CHARIOW_WEBHOOK_SECRET: Optional[str] = None
    CHARIOW_SANDBOX_MODE: bool = False
    CHARIOW_API_BASE_TEST: str = "https://api.sandbox.chariow.com/v1"

    DEFAULT_CURRENCY: str = "EUR"

    SMTP_HOST: Optional[str] = None
    SMTP_PORT: int = 587
    SMTP_USER: Optional[str] = None
    SMTP_PASSWORD: Optional[str] = None
    EMAIL_FROM: str = "noreply@chariow.com"

    HEALTH_CHECK_INTERVAL: int = 30

    ORCHESTRATOR_QUALITY_THRESHOLD: float = 0.75
    AGENT_PARALLEL_LIMIT: int = 5

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        extra = "allow"


settings = Settings()
