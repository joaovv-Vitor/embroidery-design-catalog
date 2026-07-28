from __future__ import annotations

from dataclasses import dataclass
from typing import Annotated, Literal

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.db.session import DbSession
from app.models.sessao_admin import SessaoAdmin
from app.services.auth import find_active_admin_session

SESSION_COOKIE_NAME = "admin_session"
MAX_SESSION_TOKEN_LENGTH = 256
bearer_scheme = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class AuthToken:
    value: str
    source: Literal["bearer", "cookie"]


async def get_optional_auth_token(
    request: Request,
    credentials: Annotated[
        HTTPAuthorizationCredentials | None,
        Depends(bearer_scheme),
    ],
) -> AuthToken | None:
    if credentials is not None and credentials.scheme.lower() == "bearer":
        token = credentials.credentials
        source: Literal["bearer", "cookie"] = "bearer"
    else:
        token = request.cookies.get(SESSION_COOKIE_NAME)
        source = "cookie"

    if not token or len(token) > MAX_SESSION_TOKEN_LENGTH:
        return None
    return AuthToken(value=token, source=source)


OptionalAuthToken = Annotated[AuthToken | None, Depends(get_optional_auth_token)]


async def get_required_auth_token(
    token: OptionalAuthToken,
) -> AuthToken:
    if token is None:
        raise _unauthorized()
    return token


RequiredAuthToken = Annotated[AuthToken, Depends(get_required_auth_token)]


async def get_current_admin_session(
    token: RequiredAuthToken,
    db_session: DbSession,
) -> SessaoAdmin:
    session = await find_active_admin_session(db_session, token.value)
    if session is None:
        raise _unauthorized()
    return session


CurrentAdminSession = Annotated[
    SessaoAdmin,
    Depends(get_current_admin_session),
]


def unauthorized_exception() -> HTTPException:
    return _unauthorized()


def _unauthorized() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Sessão inválida ou expirada.",
        headers={"WWW-Authenticate": "Bearer"},
    )
