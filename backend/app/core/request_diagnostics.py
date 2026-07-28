import json
import logging
from time import perf_counter
from uuid import uuid4

from starlette.datastructures import MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

logger = logging.getLogger("uvicorn.error")


def _scope_header(scope: Scope, name: bytes) -> str | None:
    for header_name, value in scope.get("headers", []):
        if header_name == name:
            return value.decode("ascii", errors="replace")[:128]
    return None


def _log_event(event: str, **fields: object) -> str:
    return json.dumps(
        {"event": event, **fields},
        ensure_ascii=True,
        separators=(",", ":"),
    )


class RequestDiagnosticsMiddleware:
    """Registra o tempo interno da aplicação sem consumir respostas streaming."""

    def __init__(self, app: ASGIApp, enabled: bool = True) -> None:
        self.app = app
        self.enabled = enabled

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or not self.enabled:
            await self.app(scope, receive, send)
            return

        request_id = uuid4().hex
        method = scope.get("method", "-")
        path = scope.get("path", "-")
        cf_ray = _scope_header(scope, b"cf-ray")
        started_at = perf_counter()
        status_code: int | None = None
        response_start_ms: float | None = None

        logger.info(
            _log_event(
                "http_request_started",
                request_id=request_id,
                method=method,
                path=path,
                cf_ray=cf_ray,
            )
        )

        async def send_with_diagnostics(message: Message) -> None:
            nonlocal response_start_ms, status_code

            if message["type"] == "http.response.start":
                status_code = message["status"]
                response_start_ms = (perf_counter() - started_at) * 1000
                headers = MutableHeaders(scope=message)
                headers["X-Request-ID"] = request_id
                headers["X-Process-Time"] = f"{response_start_ms / 1000:.6f}"
                headers.append("Server-Timing", f"app;dur={response_start_ms:.3f}")

            await send(message)

        try:
            await self.app(scope, receive, send_with_diagnostics)
        except BaseException:
            logger.exception(
                _log_event(
                    "http_request_failed",
                    request_id=request_id,
                    method=method,
                    path=path,
                    status=status_code,
                    response_start_ms=response_start_ms,
                    duration_ms=round((perf_counter() - started_at) * 1000, 3),
                    cf_ray=cf_ray,
                )
            )
            raise

        logger.info(
            _log_event(
                "http_request_finished",
                request_id=request_id,
                method=method,
                path=path,
                status=status_code,
                response_start_ms=response_start_ms,
                duration_ms=round((perf_counter() - started_at) * 1000, 3),
                cf_ray=cf_ray,
            )
        )
