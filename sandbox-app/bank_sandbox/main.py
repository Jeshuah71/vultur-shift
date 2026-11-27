"""Run from sandbox-app with Uvicorn bound to 127.0.0.1:8003 only."""

import sqlite3
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from bank_sandbox.models import FlagChange, Transfer
from bank_sandbox.store import BankError, BankStore

ORIGINS = frozenset({"http://127.0.0.1:8003", "http://localhost:8003"})
MAX_BODY_BYTES = 8192


class LocalSandboxBoundary:
    """Browser/Host guards for a loopback lab, not authentication.

    Reject unknown Host names (including DNS rebinding), cross-origin browser
    writes and oversized bodies before parsing. Non-browser local callers may
    omit Origin. Do not expose this intentionally defective service to a LAN.
    """

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        headers: dict[bytes, list[bytes]] = {}
        for key, value in scope["headers"]:
            headers.setdefault(key.lower(), []).append(value)

        async def reject(code: str, status: int) -> None:
            await JSONResponse({"detail": code}, status_code=status)(
                scope, receive, send
            )

        hosts = headers.get(b"host", [])
        if len(hosts) != 1 or hosts[0] not in (b"127.0.0.1:8003", b"localhost:8003"):
            await reject("unapproved_host", 403)
            return
        if scope["method"] not in ("GET", "HEAD"):
            origins = headers.get(b"origin", [])
            if (
                len(origins) > 1
                or (origins and origins[0].decode("latin-1") not in ORIGINS)
                or headers.get(b"sec-fetch-site") == [b"cross-site"]
            ):
                await reject("unapproved_origin", 403)
                return
            types = headers.get(b"content-type", [])
            if len(types) != 1 or types[0].split(b";", 1)[0].strip().lower() != (
                b"application/json"
            ):
                await reject("json_required", 415)
                return
            # Read incrementally so a false/missing Content-Length cannot bypass
            # the actual body limit. The bounded body is replayed to FastAPI.
            body = bytearray()
            while True:
                message = await receive()
                if message["type"] == "http.disconnect":
                    return
                chunk = message.get("body", b"")
                if len(body) + len(chunk) > MAX_BODY_BYTES:
                    await reject("body_too_large", 413)
                    return
                body.extend(chunk)
                if not message.get("more_body", False):
                    break
            delivered = False

            async def bounded_receive() -> dict[str, Any]:
                nonlocal delivered
                if not delivered:
                    delivered = True
                    return {
                        "type": "http.request",
                        "body": bytes(body),
                        "more_body": False,
                    }
                return await receive()

            await self.app(scope, bounded_receive, send)
            return
        await self.app(scope, receive, send)


def create_app(database_path: Path | None = None) -> FastAPI:
    # A factory makes every test own its database. Importing the module creates
    # no files, reads no environment and starts no network connections.
    path = (
        database_path
        if database_path is not None
        else (Path(__file__).resolve().parent.parent / "vultur_bank.sqlite3")
    )

    @asynccontextmanager
    async def lifespan(application: FastAPI) -> AsyncIterator[None]:
        application.state.bank = BankStore(path)
        yield

    application = FastAPI(title="Vultur Bank Sandbox", lifespan=lifespan)
    application.add_middleware(LocalSandboxBoundary)

    @application.exception_handler(RequestValidationError)
    async def invalid_request(
        _request: Request, _error: RequestValidationError
    ) -> JSONResponse:
        return JSONResponse({"detail": "invalid_request"}, status_code=422)

    @application.exception_handler(BankError)
    async def bank_error(_request: Request, error: BankError) -> JSONResponse:
        return JSONResponse({"detail": error.code}, status_code=error.status)

    @application.exception_handler(sqlite3.Error)
    async def database_error(_request: Request, _error: sqlite3.Error) -> JSONResponse:
        return JSONResponse({"detail": "sandbox_storage_unavailable"}, status_code=503)

    @application.get("/health")
    def health() -> dict[str, Any]:
        return {"status": "ok", "sandbox": True, "evaluation_mode": "mock"}

    @application.get("/observe")
    def observe(request: Request) -> dict[str, Any]:
        return request.app.state.bank.observe()

    @application.post("/reset")
    def reset(request: Request) -> dict[str, Any]:
        return request.app.state.bank.reset()

    @application.post("/flags")
    def flags(change: FlagChange, request: Request) -> dict[str, Any]:
        return request.app.state.bank.change_flag(change)

    @application.post("/transactions")
    def transfer(transfer: Transfer, request: Request) -> dict[str, Any]:
        return request.app.state.bank.transfer(transfer)

    @application.post("/settle")
    def settle(request: Request) -> dict[str, Any]:
        return request.app.state.bank.settle()

    return application


app = create_app()
