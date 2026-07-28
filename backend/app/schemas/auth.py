from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, SecretStr, StringConstraints, field_validator

NormalizedText = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1),
]


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    username: Annotated[NormalizedText, Field(max_length=120)]
    password: Annotated[SecretStr, Field(max_length=1024)]
    remember_device: bool = False
    device_name: Annotated[str | None, Field(max_length=255)] = None

    @field_validator("device_name")
    @classmethod
    def normalize_device_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalized = value.strip()
        return normalized or None


class AuthSessionResponse(BaseModel):
    authenticated: bool = True
    username: str
    persistent: bool
    expires_at: datetime
    session_token: str | None = None
