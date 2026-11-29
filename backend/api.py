"""Same-origin API. Start with uvicorn backend.api:create_app --factory."""
import hashlib
import re
import secrets
import time
from contextlib import asynccontextmanager
from typing import Literal

from argon2.exceptions import VerifyMismatchError
from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, field_validator

from .accounts import AccountInput, clean_name, hash_slots, hasher
from .db import migrate, open_database
from .editions import edition_routes, initialize_media
from .social import social_routes

SESSION = "__Host-gallery-session"
CHALLENGE = "__Host-gallery-challenge"
SESSION_SECONDS = 12 * 3600
WINDOW = 300
COOKIE = dict(httponly=True, secure=True, samesite="strict", path="/")


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def csrf(value):
    return digest("gallery csrf:" + value)


class Login(AccountInput):
    role: Literal["owner", "friend"]


class Visitor(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str
    normalize = field_validator("name")(clean_name)


def identity(request: Request):
    token = request.cookies.get(SESSION)
    if token:
        with request.app.state.engine.connect() as conn:
            row = conn.exec_driver_sql(
                """SELECT s.user_id, COALESCE(u.role, 'visitor') AS role, COALESCE(u.name, s.visitor_name) AS name
                   FROM sessions s LEFT JOIN users u ON u.id=s.user_id
                   WHERE s.token_hash=? AND s.expires>? AND (s.user_id IS NULL OR u.active=1)""",
                (digest(token), int(time.time())),
            ).mappings().first()
            if row:
                return dict(row)
    return None


def require_member(person=Depends(identity)):
    if not person:
        raise HTTPException(401, "Sign in required")
    return person


def require_owner(person=Depends(require_member)):
    if person["role"] != "owner":
        raise HTTPException(403, "Owner required")
    return person


def enforce_limit(conn, request, action, limit):
    now = int(time.time())
    peer = request.client.host if request.client else "unknown"
    conn.exec_driver_sql("DELETE FROM rate_limits WHERE expires<=?", (now,))
    count = conn.exec_driver_sql(
        """INSERT INTO rate_limits VALUES (?,?,1,?)
           ON CONFLICT(action,client) DO UPDATE SET attempts=attempts+1
           RETURNING attempts""", (action, peer, now + WINDOW),
    ).scalar_one()
    if count > limit:
        raise HTTPException(429, "Try again later")


def rate_limit(request, action, limit):
    with request.app.state.engine.begin() as conn:
        enforce_limit(conn, request, action, limit)


def start_session(request, response, person, user_id=None):
    token = secrets.token_urlsafe(32)
    now = int(time.time())
    with request.app.state.engine.begin() as conn:
        conn.exec_driver_sql("DELETE FROM sessions WHERE expires<=? OR token_hash=?",
                             (now, digest(request.cookies.get(SESSION, ""))))
        conn.exec_driver_sql("INSERT INTO sessions VALUES (?,?,?,?)",
                             (digest(token), user_id, None if user_id else person["name"], now + SESSION_SECONDS))
    response.set_cookie(SESSION, token, max_age=SESSION_SECONDS, **COOKIE)
    response.delete_cookie(CHALLENGE, **COOKIE)
    return {"session": person, "csrf": csrf(token)}


def create_app(data_dir=None):
    @asynccontextmanager
    async def lifespan(app):
        engine = open_database(data_dir)
        try:
            migrate(engine)
            app.state.engine = engine
            initialize_media(app)
            app.state.dummy_hash = hasher.hash(secrets.token_urlsafe(32))
            yield
        finally:
            engine.dispose()

    app = FastAPI(title="Parsa's Gallery", lifespan=lifespan, docs_url=None, redoc_url=None)

    @app.exception_handler(RequestValidationError)
    async def invalid_input(request, exc):
        return JSONResponse({"detail": "Invalid input"}, status_code=422)

    @app.middleware("http")
    async def protect(request, call_next):
        if request.method not in {"GET", "HEAD", "OPTIONS"}:
            # Image upload handlers count bytes while streaming, including chunked uploads.
            photo_upload = request.method == "PUT" and re.fullmatch(
                r"/api/(?:editions/[^/]+/slots/[^/]+/[^/]+|photos/[^/]+/image)", request.url.path,
            )
            friend_upload = request.method == "POST" and re.fullmatch(
                r"/api/photos/[^/]+/friend-upload", request.url.path,
            )
            if not (photo_upload or friend_upload):
                length = request.headers.get("content-length", "0" if request.method == "DELETE" else "")
                if not length.isascii() or not length.isdecimal() or len(length) > 6 or int(length) > 8192:
                    return JSONResponse({"detail": "Body length missing or too large"}, status_code=413)
            cookie = request.cookies.get(SESSION) or request.cookies.get(CHALLENGE)
            provided = request.headers.get("x-csrf-token", "")
            if not cookie or not provided.isascii() or not secrets.compare_digest(csrf(cookie), provided):
                return JSONResponse({"detail": "Invalid CSRF token"}, status_code=403)
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        return response

    @app.get("/api/health")
    def health(request: Request):
        with request.app.state.engine.connect() as conn:
            conn.exec_driver_sql("SELECT 1 FROM categories LIMIT 1").scalar_one()
        return {"status": "ok"}

    @app.get("/api/session")
    def session(request: Request, response: Response, person=Depends(identity)):
        token = request.cookies.get(SESSION)
        if not person:
            if token:
                response.delete_cookie(SESSION, **COOKIE)
            token = request.cookies.get(CHALLENGE) or secrets.token_urlsafe(32)
            response.set_cookie(CHALLENGE, token, max_age=1800, **COOKIE)
        public = {"role": person["role"], "name": person["name"]} if person else None
        return {"session": public, "csrf": csrf(token)}

    @app.post("/api/auth/login")
    def login(body: Login, request: Request, response: Response):
        rate_limit(request, "login", 10)
        with request.app.state.engine.connect() as conn:
            row = conn.exec_driver_sql("SELECT * FROM users WHERE email=? AND active=1",
                                       (body.email,)).mappings().first()
        with hash_slots:
            try:
                hasher.verify(row["password_hash"] if row else request.app.state.dummy_hash, body.password)
            except VerifyMismatchError:
                raise HTTPException(401, "Invalid credentials") from None
        if not row or row["role"] != body.role:
            raise HTTPException(401, "Invalid credentials")
        return start_session(request, response, {"role": row["role"], "name": row["name"]}, row["id"])

    @app.post("/api/auth/visitor")
    def visitor(body: Visitor, request: Request, response: Response):
        rate_limit(request, "visitor", 30)
        return start_session(request, response, {"role": "visitor", "name": body.name})

    @app.post("/api/auth/logout")
    def logout(request: Request, response: Response):
        with request.app.state.engine.begin() as conn:
            conn.exec_driver_sql("DELETE FROM sessions WHERE token_hash=?", (digest(request.cookies.get(SESSION, "")),))
        response.delete_cookie(SESSION, **COOKIE)
        response.delete_cookie(CHALLENGE, **COOKIE)
        return {"session": None}

    @app.get("/api/entry")
    def entry(request: Request):
        with request.app.state.engine.connect() as conn:
            return dict(conn.exec_driver_sql(
                "SELECT key,value FROM site_content WHERE key IN ('title','entryOwner','entryFriend','entryVisitor')"
            ).all())

    @app.get("/api/content")
    def content(request: Request, person=Depends(require_member)):
        with request.app.state.engine.connect() as conn:
            conn.exec_driver_sql("BEGIN")
            copy = dict(conn.exec_driver_sql("SELECT key,value FROM site_content").all())
            copy["categories"] = dict(conn.exec_driver_sql("SELECT key,title FROM categories").all())
        return copy

    app.include_router(edition_routes(require_member, require_owner))
    app.include_router(social_routes(require_member, require_owner, enforce_limit))
    return app
