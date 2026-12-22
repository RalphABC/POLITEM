"""Configuracion centralizada (patron Singleton via get_settings)."""
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

RAIZ = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="POLITEM_", env_file=".env", extra="ignore")

    env: str = "dev"  # dev | prod
    secret_key: str = "dev-inseguro-cambiar"
    # SQLite por defecto (arranque sin instalar nada); PostgreSQL+pgvector en el piloto.
    database_url: str = f"sqlite:///{(RAIZ / 'var' / 'politem.db').as_posix()}"
    admin_database_url: str = ""  # DDL/migraciones en PostgreSQL (rol propietario)
    var_dir: str = str(RAIZ / "var")

    llm_provider: str = "plantilla"  # plantilla | ollama
    ollama_url: str = "http://localhost:11434"
    ollama_model: str = "llama3.1:8b"
    ollama_timeout: float = 120.0

    embedding_provider: str = "hash"  # hash | e5
    embedding_model: str = "intfloat/multilingual-e5-small"
    embedding_dim: int = 256

    valor_residual: float = 0.10
    dias_constatacion_vencida: int = 365
    dias_aviso_devolucion: int = 30

    ciudad: str = "Riobamba"
    institucion: str = "ESCUELA SUPERIOR POLITÉCNICA DE CHIMBORAZO"
    acta_secuencia_inicial: int = 1

    password_min_len: int = 15
    sesion_horas: int = 8
    login_max_intentos: int = 5
    login_bloqueo_min: int = 15
    token_firma_min: int = 10

    @property
    def es_prod(self) -> bool:
        return self.env == "prod"

    @property
    def es_postgres(self) -> bool:
        return self.database_url.startswith("postgresql")


@lru_cache
def get_settings() -> Settings:
    return Settings()
