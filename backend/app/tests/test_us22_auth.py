from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone

import pytest
from httpx import ASGITransport, AsyncClient
from pwdlib import PasswordHash
from pwdlib.hashers.argon2 import Argon2Hasher

from app.core.config import Settings, get_settings
from app.db.session import get_db_session
from app.main import app
from app.models.sessao_admin import SessaoAdmin

TEST_PASSWORD = "uma-senha-forte"
TEST_PASSWORD_HASH = PasswordHash(
    (
        Argon2Hasher(
            time_cost=1,
            memory_cost=1024,
            parallelism=1,
        ),
    )
).hash(TEST_PASSWORD)


@pytest.fixture(autouse=True)
def run_password_verification_inline(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def run_immediately(function: object, *args: object) -> object:
        return function(*args)  # type: ignore[operator]

    monkeypatch.setattr(
        "app.api.routes.v1.auth.run_in_threadpool",
        run_immediately,
    )


class _Session:
    def __init__(self) -> None:
        self.sessoes: list[SessaoAdmin] = []
        self.commits = 0

    def add(self, sessao: SessaoAdmin) -> None:
        self.sessoes.append(sessao)

    async def scalar(self, query: object) -> SessaoAdmin | None:
        params = query.compile().params  # type: ignore[attr-defined]
        token_hash = next(
            (
                value
                for value in params.values()
                if isinstance(value, str) and len(value) == 64
            ),
            None,
        )
        return next(
            (
                sessao
                for sessao in self.sessoes
                if sessao.token_hash == token_hash
            ),
            None,
        )

    async def commit(self) -> None:
        self.commits += 1


@asynccontextmanager
async def _auth_client(
    *,
    password_hash: str = TEST_PASSWORD_HASH,
) -> AsyncIterator[tuple[AsyncClient, _Session]]:
    session = _Session()
    settings = Settings(
        _env_file=None,
        app_env="development",
        admin_username="admin",
        admin_password_hash=password_hash,
        admin_session_ttl_hours=8,
        admin_persistent_session_ttl_days=30,
    )

    async def override_session() -> AsyncIterator[_Session]:
        yield session

    async def override_settings() -> Settings:
        return settings

    app.dependency_overrides[get_db_session] = override_session
    app.dependency_overrides[get_settings] = override_settings
    transport = ASGITransport(app=app)
    try:
        async with AsyncClient(
            transport=transport,
            base_url="http://test",
        ) as client:
            yield client, session
    finally:
        app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_login_creates_persistent_session_without_storing_raw_token() -> None:
    async with _auth_client() as (client, session):
        response = await client.post(
            "/api/v1/auth/login",
            json={
                "username": "admin",
                "password": TEST_PASSWORD,
                "remember_device": True,
                "device_name": "Notebook da bordadeira",
            },
        )

        assert response.status_code == 200
        data = response.json()
        assert data["authenticated"] is True
        assert data["username"] == "admin"
        assert data["persistent"] is True
        assert data["session_token"]
        assert session.sessoes[0].token_hash != data["session_token"]
        assert len(session.sessoes[0].token_hash) == 64
        assert session.sessoes[0].dispositivo == "Notebook da bordadeira"

        cookie = response.headers["set-cookie"]
        assert "admin_session=" in cookie
        assert "HttpOnly" in cookie
        assert "SameSite=lax" in cookie

        current = await client.get("/api/v1/auth/me")

    assert current.status_code == 200
    assert current.json()["username"] == "admin"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("username", "password"),
    [
        ("outra-pessoa", TEST_PASSWORD),
        ("admin", "senha-incorreta"),
    ],
)
async def test_login_rejects_invalid_credentials_with_same_response(
    username: str,
    password: str,
) -> None:
    async with _auth_client() as (client, session):
        response = await client.post(
            "/api/v1/auth/login",
            json={
                "username": username,
                "password": password,
            },
        )

    assert response.status_code == 401
    assert response.json() == {"detail": "Usuário ou senha inválidos."}
    assert session.sessoes == []


@pytest.mark.asyncio
async def test_login_refuses_to_start_without_password_hash() -> None:
    async with _auth_client(password_hash="") as (client, session):
        response = await client.post(
            "/api/v1/auth/login",
            json={
                "username": "admin",
                "password": TEST_PASSWORD,
            },
        )

    assert response.status_code == 503
    assert response.json() == {
        "detail": "Autenticação administrativa não configurada."
    }
    assert session.sessoes == []


@pytest.mark.asyncio
async def test_refresh_rotates_bearer_token_and_invalidates_previous_token() -> None:
    async with _auth_client() as (client, _session):
        login = await client.post(
            "/api/v1/auth/login",
            json={
                "username": "admin",
                "password": TEST_PASSWORD,
                "remember_device": True,
            },
        )
        old_token = login.json()["session_token"]

        transport = ASGITransport(app=app)
        async with AsyncClient(
            transport=transport,
            base_url="http://test",
        ) as desktop_client:
            refreshed = await desktop_client.post(
                "/api/v1/auth/refresh",
                headers={"Authorization": f"Bearer {old_token}"},
            )
            new_token = refreshed.json()["session_token"]

            old_session = await desktop_client.get(
                "/api/v1/auth/me",
                headers={"Authorization": f"Bearer {old_token}"},
            )
            new_session = await desktop_client.get(
                "/api/v1/auth/me",
                headers={"Authorization": f"Bearer {new_token}"},
            )

    assert refreshed.status_code == 200
    assert new_token != old_token
    assert old_session.status_code == 401
    assert new_session.status_code == 200


@pytest.mark.asyncio
async def test_expired_session_is_rejected() -> None:
    async with _auth_client() as (client, session):
        login = await client.post(
            "/api/v1/auth/login",
            json={
                "username": "admin",
                "password": TEST_PASSWORD,
                "remember_device": True,
            },
        )
        session.sessoes[0].expira_em = datetime.now(timezone.utc) - timedelta(
            seconds=1
        )

        current = await client.get(
            "/api/v1/auth/me",
            headers={
                "Authorization": (
                    f"Bearer {login.json()['session_token']}"
                )
            },
        )

    assert current.status_code == 401
    assert current.json() == {"detail": "Sessão inválida ou expirada."}


@pytest.mark.asyncio
async def test_logout_revokes_session_and_removes_cookie() -> None:
    async with _auth_client() as (client, session):
        await client.post(
            "/api/v1/auth/login",
            json={
                "username": "admin",
                "password": TEST_PASSWORD,
            },
        )

        logout = await client.post("/api/v1/auth/logout")
        current = await client.get("/api/v1/auth/me")

    assert logout.status_code == 204
    assert "admin_session=" in logout.headers["set-cookie"]
    assert "Max-Age=0" in logout.headers["set-cookie"]
    assert session.sessoes[0].revogado_em is not None
    assert current.status_code == 401


def test_auth_routes_are_documented() -> None:
    paths = app.openapi()["paths"]

    assert "post" in paths["/api/v1/auth/login"]
    assert "post" in paths["/api/v1/auth/refresh"]
    assert "get" in paths["/api/v1/auth/me"]
    assert "post" in paths["/api/v1/auth/logout"]
