from functools import lru_cache
from pathlib import Path
from typing import Self

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BACKEND_DIR / ".env", extra="ignore")

    app_name: str = "Embroidery Design Catalog"
    app_env: str = "development"
    app_version: str = "unknown"
    request_diagnostics_enabled: bool = True
    database_url: str = "postgresql+asyncpg://usuario:senha@localhost:5432/catalogo_bordados"
    s3_endpoint_url: str = "http://localhost:9000"
    s3_access_key: str = "trocar_por_chave"
    s3_secret_key: str = "trocar_por_segredo"
    s3_bucket: str = "matrizes-bordado"
    s3_region: str = "us-east-1"
    api_public_url: str = "http://localhost:8000"
    frontend_public_url: str = "http://localhost:5173"
    max_upload_size_bytes: int = 50 * 1024 * 1024
    max_zip_download_size_bytes: int = Field(
        default=1024 * 1024 * 1024,
        ge=1,
    )
    trash_retention_days: int = Field(default=30, ge=1)
    admin_username: str = Field(default="admin", min_length=1, max_length=120)
    admin_password_hash: str = ""
    admin_session_ttl_hours: int = Field(default=8, ge=1, le=24)
    admin_persistent_session_ttl_days: int = Field(default=30, ge=1, le=90)
    cors_allowed_origins: list[str] = Field(
        default_factory=lambda: [
            "http://localhost:5173",
            "http://127.0.0.1:5173",
        ]
    )

    @model_validator(mode="after")
    def require_admin_password_outside_local_environments(self) -> Self:
        if self.app_env.lower() not in {"development", "test"} and not self.admin_password_hash.strip():
            raise ValueError("ADMIN_PASSWORD_HASH must be configured outside development and test environments")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
