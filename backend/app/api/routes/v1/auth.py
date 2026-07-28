from __future__ import annotations

from datetime import datetime, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response, status
from starlette.concurrency import run_in_threadpool

from app.api.dependencies.auth import (
    SESSION_COOKIE_NAME,
    CurrentAdminSession,
    OptionalAuthToken,
    RequiredAuthToken,
    unauthorized_exception,
)
from app.core.config import Settings, get_settings
from app.db.session import DbSession
from app.schemas.auth import AuthSessionResponse, LoginRequest
from app.services.auth import (
    AuthConfigurationError,
    create_admin_session,
    revoke_admin_session,
    rotate_admin_session,
    verify_admin_credentials,
)

router = APIRouter(prefix="/auth", tags=["autenticação"])
SettingsDep = Annotated[Settings, Depends(get_settings)]


def _cookie_is_secure(settings: Settings) -> bool:
    return settings.app_env.lower() not in {"development", "test"}


def _set_session_cookie(
    response: Response,
    *,
    token: str,
    persistent: bool,
    expires_at: datetime,
    settings: Settings,
) -> None:
    max_age = None
    if persistent:
        max_age = max(
            0,
            int((expires_at - datetime.now(timezone.utc)).total_seconds()),
        )
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=token,
        max_age=max_age,
        httponly=True,
        secure=_cookie_is_secure(settings),
        samesite="lax",
        path="/api/v1",
    )


def _delete_session_cookie(
    response: Response,
    *,
    settings: Settings,
) -> None:
    response.delete_cookie(
        key=SESSION_COOKIE_NAME,
        httponly=True,
        secure=_cookie_is_secure(settings),
        samesite="lax",
        path="/api/v1",
    )


@router.post(
    "/login",
    response_model=AuthSessionResponse,
    responses={
        401: {"description": "Usuário ou senha inválidos"},
        503: {"description": "Autenticação não configurada"},
    },
)
async def login(
    data: LoginRequest,
    response: Response,
    db_session: DbSession,
    settings: SettingsDep,
) -> AuthSessionResponse:
    try:
        credentials_are_valid = await run_in_threadpool(
            verify_admin_credentials,
            data.username,
            data.password.get_secret_value(),
            settings,
        )
    except AuthConfigurationError as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Autenticação administrativa não configurada.",
        ) from error

    if not credentials_are_valid:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Usuário ou senha inválidos.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    issued = await create_admin_session(
        db_session,
        persistent=data.remember_device,
        device_name=data.device_name,
        settings=settings,
    )
    _set_session_cookie(
        response,
        token=issued.raw_token,
        persistent=issued.record.persistente,
        expires_at=issued.record.expira_em,
        settings=settings,
    )
    return AuthSessionResponse(
        username=settings.admin_username,
        persistent=issued.record.persistente,
        expires_at=issued.record.expira_em,
        session_token=(
            issued.raw_token
            if issued.record.persistente
            else None
        ),
    )


@router.post(
    "/refresh",
    response_model=AuthSessionResponse,
    responses={401: {"description": "Sessão inválida ou expirada"}},
)
async def refresh_session(
    response: Response,
    token: RequiredAuthToken,
    db_session: DbSession,
    settings: SettingsDep,
) -> AuthSessionResponse:
    issued = await rotate_admin_session(
        db_session,
        token.value,
        settings=settings,
    )
    if issued is None:
        raise unauthorized_exception()

    _set_session_cookie(
        response,
        token=issued.raw_token,
        persistent=issued.record.persistente,
        expires_at=issued.record.expira_em,
        settings=settings,
    )
    return AuthSessionResponse(
        username=settings.admin_username,
        persistent=issued.record.persistente,
        expires_at=issued.record.expira_em,
        session_token=(
            issued.raw_token
            if token.source == "bearer"
            else None
        ),
    )


@router.get(
    "/me",
    response_model=AuthSessionResponse,
    responses={401: {"description": "Sessão inválida ou expirada"}},
)
async def current_session(
    admin_session: CurrentAdminSession,
    settings: SettingsDep,
) -> AuthSessionResponse:
    return AuthSessionResponse(
        username=settings.admin_username,
        persistent=admin_session.persistente,
        expires_at=admin_session.expira_em,
    )


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    response: Response,
    token: OptionalAuthToken,
    db_session: DbSession,
    settings: SettingsDep,
) -> None:
    if token is not None:
        await revoke_admin_session(db_session, token.value)
    _delete_session_cookie(response, settings=settings)
