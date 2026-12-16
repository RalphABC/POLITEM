"""Configuracion centralizada (patron Singleton via get_settings)."""
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="POLITEM_", env_file=".env", extra="ignore")

    env: str = "dev"
    secret_key: str = "dev-inseguro-cambiar"
    database_url: str = "postgresql+psycopg://politem:politem@localhost:5432/politem"
    llm_provider: str = "plantilla"  # plantilla | ollama
    ollama_url: str = "http://localhost:11434"
    ollama_model: str = "llama3.1:8b"
    embedding_model: str = "intfloat/multilingual-e5-small"
    valor_residual: float = 0.10
    dias_constatacion_vencida: int = 365


@lru_cache
def get_settings() -> Settings:
    return Settings()
