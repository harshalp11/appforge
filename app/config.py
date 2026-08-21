"""
Central config. Every other module reads settings from here instead of
calling os.environ directly — keeps env-var access in exactly one place.
"""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # --- App ---
    environment: str = "development"
    log_level: str = "info"

    # --- Database ---
    database_url: str = "postgresql://appforge:appforge@db:5432/appforge"

    # --- Redis / Queue ---
    redis_url: str = "redis://redis:6379/0"

    # --- LLM backend ---
    llm_provider: str = "ollama"  # "ollama" | "anthropic" | "openai"
    ollama_base_url: str = "http://host.docker.internal:11434"
    ollama_model: str = "llama3.1:8b"
    llm_api_key: str = ""

    # --- GitHub App (Session 2+) ---
    github_app_id: str = ""
    github_app_private_key: str = ""
    github_webhook_secret: str = ""


@lru_cache
def get_settings() -> Settings:
    """Cached so we don't re-parse .env on every import."""
    return Settings()
