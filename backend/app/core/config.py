from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+asyncpg://specforge:specforge@localhost:5432/specforge"
    llm_provider: str = "gemini"  # gemini | mock
    gemini_api_key: str = ""
    gemini_primary_model: str = "gemini-4-hydrogen"
    gemini_fallback_model: str = "gemini-3.5-flash-lite"
    gemini_embedding_model: str = "gemini-embedding-001"
    gemini_rpm_limit: int = 10
    gemini_min_interval_sec: float = 0.5
    gemini_timeout_sec: float = 25.0
    gemini_max_retries: int = 2
    gemini_retry_budget_sec: float = 25.0
    gemini_fallback_cache_ttl_sec: float = 60.0
    gemini_cooldown_sec: float = 20.0
    gemini_cooldown_threshold: int = 2
    gemini_conserve_quota: bool = True
    gemini_allow_mock_fallback: bool = True

    similarity_threshold: float = 0.55
    langfuse_public_key: str = ""
    langfuse_secret_key: str = ""
    langfuse_host: str = "https://cloud.langfuse.com"


settings = Settings()
