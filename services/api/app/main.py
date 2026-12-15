import logging
import os
import secrets
import time
from collections import deque
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from typing import Annotated
from uuid import UUID, uuid4

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from fastapi import APIRouter, Depends, FastAPI, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, SecretStr
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from starlette.exceptions import HTTPException as HTTPError
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app.db import engine

if os.getenv("APP_ENV", "local") not in {"local", "test"}:
    raise RuntimeError("Demo credentials are restricted to local and test environments")
app = FastAPI()
app.add_middleware(
    TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "testserver"]
)
attempts = deque()

api = APIRouter(prefix="/api/v1")
hasher = PasswordHasher()
dummy = hasher.hash(secrets.token_hex())
cookie = "__Host-careflow"


class Credentials(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: SecretStr = Field(min_length=1, max_length=256)


class Identity(BaseModel):
    membership_id: UUID = Field(exclude=True)
    email: str
    tenant_id: UUID
    name: str
    role: str


@app.middleware("http")
async def trace(request: Request, call_next):
    request.state.id = str(uuid4())
    if request.method == "POST":
        length = request.headers.get("content-length", "")
        limit = (
            11 * 1024 * 1024
            if request.url.path.endswith("/documents")
            else 1100000
            if request.url.path.endswith("/fhir/import")
            else 65536
        )
        if not length.isdecimal() or len(length) > 12 or int(length) > limit:
            return await error(
                request, HTTPError(413, "Request too large or missing length")
            )
        if request.url.path.endswith("/login"):
            now = time.monotonic()
            while attempts and attempts[0] < now - 60:
                attempts.popleft()
            if len(attempts) >= 60:
                return await error(request, HTTPError(429, "Too many login attempts"))
            attempts.append(now)
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Request-ID"] = request.state.id
    logging.getLogger("uvicorn.error").info(
        '{"request_id":"%s","status":%d}', request.state.id, response.status_code
    )
    return response


@app.exception_handler(HTTPError)
async def error(request: Request, exc: HTTPError):
    return JSONResponse(
        {
            "code": f"http_{exc.status_code}",
            "message": exc.detail,
            "request_id": request.state.id,
        },
        status_code=exc.status_code,
    )


@app.exception_handler(RequestValidationError)
async def invalid(request: Request, exc: RequestValidationError):
    return await error(request, HTTPError(422, "Invalid input"))


@app.exception_handler(SQLAlchemyError)
async def unavailable(request: Request, exc: SQLAlchemyError):
    return await error(request, HTTPError(503, "Database unavailable"))


def guard(request: Request):
    # Cross-origin browser requests require a preflight. No CORS origins are enabled.
    if request.headers.get("x-careflow") != "1":
        raise HTTPException(403, "Missing request header")


def digest(token: str) -> str:
    return sha256(token.encode()).hexdigest()


def current(request: Request) -> Identity:
    with engine.connect() as db:
        row = (
            db.execute(
                text("""
            SELECT m.id membership_id,u.email, m.tenant_id, o.name, m.role FROM sessions s
            JOIN memberships m ON (m.tenant_id,m.id)=(s.tenant_id,s.membership_id)
            JOIN users u ON u.id=m.user_id JOIN organizations o ON o.id=m.tenant_id
            WHERE s.token_hash=:key AND s.expires_at>CURRENT_TIMESTAMP
        """),
                {"key": digest(request.cookies.get(cookie, ""))},
            )
            .mappings()
            .first()
        )
    if not row:
        raise HTTPException(401, "Sign in required")
    return Identity.model_validate(row)


@api.post("/login", dependencies=[Depends(guard)])
def login(body: Credentials, response: Response):
    with engine.connect() as db:
        row = db.execute(
            text("""SELECT u.password_hash,m.id,m.tenant_id FROM users u
            JOIN memberships m ON m.user_id=u.id WHERE u.email=:email"""),
            {"email": body.email.strip().lower()},
        ).first()
    try:
        hasher.verify(
            row.password_hash if row else dummy, body.password.get_secret_value()
        )
    except VerifyMismatchError:
        raise HTTPException(401, "Invalid credentials") from None
    if not row:
        raise HTTPException(401, "Invalid credentials")
    token = secrets.token_urlsafe(32)
    with engine.begin() as db:
        db.execute(text("DELETE FROM sessions WHERE expires_at<=CURRENT_TIMESTAMP"))
        db.execute(
            text("""INSERT INTO sessions(id,token_hash,membership_id,tenant_id,expires_at)
            VALUES (:id,:key,:mid,:tenant,:expiry)"""),
            {
                "id": uuid4(),
                "key": digest(token),
                "mid": row.id,
                "tenant": row.tenant_id,
                "expiry": datetime.now(UTC) + timedelta(hours=1),
            },
        )
    response.set_cookie(
        cookie, token, max_age=3600, secure=True, httponly=True, samesite="strict"
    )
    return {"authenticated": True}


@api.post("/logout", dependencies=[Depends(guard)])
def logout(request: Request, response: Response):
    with engine.begin() as db:
        db.execute(
            text("DELETE FROM sessions WHERE token_hash=:key"),
            {"key": digest(request.cookies.get(cookie, ""))},
        )
    response.delete_cookie(cookie, secure=True, httponly=True, samesite="strict")
    return {"authenticated": False}


@api.get("/me")
def me(user: Annotated[Identity, Depends(current)]) -> Identity:
    return user


@api.get("/organizations/{tenant_id}")
def organization(tenant_id: UUID, user: Annotated[Identity, Depends(current)]):
    if tenant_id != user.tenant_id:
        raise HTTPException(404, "Workspace not found")
    if user.role != "admin":
        raise HTTPException(403, "Administrator required")
    return {"id": tenant_id, "name": user.name}


@api.get("/health/live")
def live():
    return {"live": True}


@api.get("/health/ready")
def ready():
    with engine.connect() as db:
        if db.scalar(text("SELECT count(DISTINCT tenant_id) FROM memberships")) < 2:
            raise HTTPException(503, "Seed incomplete")
    return {"ready": True}


from app.analytics import router as analytics
from app.assistant import router as assistant
from app.benefits import router as benefits
from app.fhir import router as fhir
from app.routes import router
from app.summaries import router as summaries

api.include_router(analytics)
api.include_router(benefits)
api.include_router(fhir)
api.include_router(summaries)
api.include_router(assistant)
api.include_router(router)
app.include_router(api)
