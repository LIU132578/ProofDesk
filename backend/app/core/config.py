from functools import lru_cache
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

# Resolve repo-root .env regardless of whether command runs from repo root or backend/
_ENV_FILE = Path(__file__).resolve().parents[3] / ".env"


def normalize_database_url(raw_url: str) -> str:
    """Normalize cloud PostgreSQL URLs (postgres:// or postgresql://) to psycopg v3 driver."""
    url = raw_url.strip()
    if url.startswith("postgres://"):
        return "postgresql+psycopg://" + url[len("postgres://") :]
    if url.startswith("postgresql://"):
        return "postgresql+psycopg://" + url[len("postgresql://") :]
    return url


class Settings(BaseSettings):
    app_name: str = "proofdesk-api"
    app_version: str = "0.1.0"
    app_env: str = "development"
    log_level: str = "INFO"
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:4173,http://127.0.0.1:4173"
    database_url: str = "postgresql+psycopg://proofdesk:proofdesk_dev_password@localhost:5432/proofdesk"
    llm_provider: str = "tokenhub"
    llm_mode: str = "mock"
    llm_base_url: str = "https://tokenhub.tencentmaas.com/v1"
    llm_api_key: str = ""
    llm_model: str = "deepseek-v4.1-flash-1017"
    llm_timeout_seconds: float = 25.0
    llm_cost_per_1m_tokens_usd: float = 0.35
    tool_timeout_seconds: float = 5.0
    prompt_version: str = "v1.0.0"

    # M7a security & governance controls
    max_request_body_bytes: int = 65536
    rate_limit_enabled: bool = True
    rate_limit_read_per_minute: int = 180
    rate_limit_write_per_minute: int = 60
    rate_limit_agent_per_minute: int = 20

    model_config = SettingsConfigDict(
        env_file=str(_ENV_FILE),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def normalized_database_url(self) -> str:
        return normalize_database_url(self.database_url)


@lru_cache
def get_settings() -> Settings:
    return Settings()
