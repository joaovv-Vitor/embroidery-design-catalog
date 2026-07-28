from __future__ import annotations

import hashlib
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from pwdlib import PasswordHash
from pwdlib.exceptions import UnknownHashError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.models.sessao_admin import SessaoAdmin

PASSWORD_HASHER = PasswordHash.recommended()
SESSION_TOKEN_BYTES = 32


class AuthConfigurationError(RuntimeError):
    pass


@dataclass(frozen=True)
class IssuedAdminSession:
    record: SessaoAdmin
    raw_token: str


def verify_admin_credentials(
    username: str,
    password: str,
    settings: Settings,
) -> bool:
    if not settings.admin_password_hash:
        raise AuthConfigurationError("ADMIN_PASSWORD_HASH is not configured")

    username_matches = secrets.compare_digest(
        username.encode("utf-8"),
        settings.admin_username.encode("utf-8"),
    )
    try:
        password_matches = PASSWORD_HASHER.verify(
            password,
            settings.admin_password_hash,
        )
    except UnknownHashError as error:
        raise AuthConfigurationError(
            "ADMIN_PASSWORD_HASH is not a supported password hash"
        ) from error

    return username_matches and password_matches


def hash_session_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def _new_session_token() -> str:
    return secrets.token_urlsafe(SESSION_TOKEN_BYTES)


def _session_expiration(
    *,
    persistent: bool,
    settings: Settings,
    now: datetime,
) -> datetime:
    if persistent:
        return now + timedelta(days=settings.admin_persistent_session_ttl_days)
    return now + timedelta(hours=settings.admin_session_ttl_hours)


def is_session_active(
    session: SessaoAdmin,
    *,
    now: datetime | None = None,
) -> bool:
    current_time = now or datetime.now(timezone.utc)
    return session.revogado_em is None and session.expira_em > current_time


async def create_admin_session(
    db_session: AsyncSession,
    *,
    persistent: bool,
    device_name: str | None,
    settings: Settings,
) -> IssuedAdminSession:
    now = datetime.now(timezone.utc)
    raw_token = _new_session_token()
    record = SessaoAdmin(
        token_hash=hash_session_token(raw_token),
        persistente=persistent,
        dispositivo=device_name,
        criado_em=now,
        expira_em=_session_expiration(
            persistent=persistent,
            settings=settings,
            now=now,
        ),
        ultimo_uso_em=now,
    )
    db_session.add(record)
    await db_session.commit()
    return IssuedAdminSession(record=record, raw_token=raw_token)


async def find_admin_session(
    db_session: AsyncSession,
    raw_token: str,
    *,
    lock_for_update: bool = False,
) -> SessaoAdmin | None:
    query = select(SessaoAdmin).where(
        SessaoAdmin.token_hash == hash_session_token(raw_token)
    )
    if lock_for_update:
        query = query.with_for_update()
    return await db_session.scalar(query)


async def find_active_admin_session(
    db_session: AsyncSession,
    raw_token: str,
    *,
    lock_for_update: bool = False,
) -> SessaoAdmin | None:
    record = await find_admin_session(
        db_session,
        raw_token,
        lock_for_update=lock_for_update,
    )
    if record is None or not is_session_active(record):
        return None
    return record


async def rotate_admin_session(
    db_session: AsyncSession,
    raw_token: str,
    *,
    settings: Settings,
) -> IssuedAdminSession | None:
    record = await find_active_admin_session(
        db_session,
        raw_token,
        lock_for_update=True,
    )
    if record is None:
        return None

    now = datetime.now(timezone.utc)
    new_raw_token = _new_session_token()
    record.token_hash = hash_session_token(new_raw_token)
    record.expira_em = _session_expiration(
        persistent=record.persistente,
        settings=settings,
        now=now,
    )
    record.ultimo_uso_em = now
    await db_session.commit()
    return IssuedAdminSession(record=record, raw_token=new_raw_token)


async def revoke_admin_session(
    db_session: AsyncSession,
    raw_token: str,
) -> bool:
    record = await find_admin_session(
        db_session,
        raw_token,
        lock_for_update=True,
    )
    if record is None or record.revogado_em is not None:
        return False

    record.revogado_em = datetime.now(timezone.utc)
    await db_session.commit()
    return True
