import pytest
from pydantic import ValidationError

from app.core.config import Settings


def test_production_requires_an_administrative_password_hash() -> None:
    with pytest.raises(
        ValidationError,
        match="ADMIN_PASSWORD_HASH",
    ):
        Settings(
            _env_file=None,
            app_env="production",
            admin_password_hash=" ",
        )


def test_production_accepts_a_configured_administrative_password_hash() -> None:
    settings = Settings(
        _env_file=None,
        app_env="production",
        admin_password_hash="$argon2id$hash-configurado",
    )

    assert settings.admin_username == "admin"
