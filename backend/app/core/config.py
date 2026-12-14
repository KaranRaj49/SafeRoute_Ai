"""Application settings loaded from environment variables."""

from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Typed application configuration using Pydantic v2 BaseSettings."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # Application
    APP_ENV: Literal["development", "test", "staging", "production"] = "development"
    APP_NAME: str = "SafeRoute AI"
    APP_VERSION: str = "0.1.0"
    LOG_LEVEL: str = "INFO"
    CORS_ORIGINS: list[str] = Field(default_factory=lambda: ["http://localhost:5173"])

    # Database
    DATABASE_URL: str = "sqlite+pysqlite:///./saferoute_local.db"
    TEST_DATABASE_URL: str = "sqlite+pysqlite:///./test_saferoute.db"
    DB_ECHO: bool = False

    # OpenAI (never hardcoded; must be provided via env)
    OPENAI_API_KEY: str = ""
    OPENAI_CHAT_MODEL: str = "gpt-4o-mini"
    OPENAI_SUPERVISOR_MODEL: str = "gpt-4o-mini"
    OPENAI_EMBEDDING_MODEL: str = "text-embedding-3-small"

    # RAG / ChromaDB
    CHROMA_PERSIST_DIR: str = "./data/chroma"
    CHROMA_COLLECTION_NAME: str = "road_safety_kb"
    RAG_CHUNK_SIZE: int = 900
    RAG_CHUNK_OVERLAP: int = 150
    RAG_TOP_K: int = 5
    RAG_MIN_RELEVANCE_SCORE: float = 0.35
    UPLOAD_DIR: str = "./data/uploads"
    MAX_UPLOAD_MB: int = 25

    # Routing & Geocoding
    OSRM_BASE_URL: str = "http://localhost:5000"
    OSRM_TIMEOUT_SECONDS: float = 10.0
    GEOCODER_PROVIDER: str = "hybrid_karachi"
    NOMINATIM_BASE_URL: str = "https://nominatim.openstreetmap.org"
    NOMINATIM_USER_AGENT: str = "SafeRouteAI/1.0 (contact@saferoute.local)"
    DEFAULT_CITY_CENTER_LAT: float = 24.8607
    DEFAULT_CITY_CENTER_LNG: float = 67.0011


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()

