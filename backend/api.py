"""Same-origin session API. The legacy frontend is deliberately served separately."""
import hashlib
import re
import secrets
import time
from contextlib import asynccontextmanager

from argon2.exceptions import VerifyMismatchError
from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy import text

from backend.accounts import Credentials, Visitor, hasher
from backend.database import check_schema, open_database

COOKIE = "__Host-gallery"
SESSION_TTL = 12 * 60 * 60
ATTEMPT_WINDOW = 60
ATTEMPT_LIMIT = 5
AUTH_BODY_LIMIT = 8192


def digest(value):
    return hashlib.sha256(value.encode("ascii")).hexdigest()


def cookie_token(request):
    value = request.cookies.get(COOKIE, "")
    return value if re.fullmatch(r"[A-Za-z0-9_-]{43}", value) else None


def csrf_token(token):
    return digest("csrf/" + token)


def verify_csrf(request: Request):
    token = cookie_token(request)
    supplied = request.headers.get("x-csrf-token", "")
    if not token or not supplied.isascii() or not secrets.compare_digest(supplied, csrf_token(token)):
        raise HTTPException(403, "Refresh the session and try again.")


class AuthBodyLimit:
    """Cap JSON bodies before parsing, including requests without Content-Length."""
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if (scope["type"] != "http" or scope["method"] != "POST"
                or not scope["path"].startswith("/api/auth/")):
            return await self.app(scope, receive, send)
        body = bytearray()
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            chunk = message["body"]
            if len(body) + len(chunk) > AUTH_BODY_LIMIT:
                response = JSONResponse({"detail": "Request too large."}, status_code=413)
                return await response(scope, receive, send)
            body.extend(chunk)
            if not message.get("more_body"):
                break

        async def replay():
            nonlocal body
            if body is None:
                return await receive()
            message = {"type": "http.request", "body": bytes(body)}
            body = None
            return message

        await self.app(scope, replay, send)


def check_rate(engine, request, action):
    # Use the peer supplied by the ASGI server, never a client-supplied header.
    peer = request.client.host if request.client else "unknown"
    now = int(time.time())
    with engine.begin() as connection:
        connection.execute(text("DELETE FROM auth_limits WHERE expires_at <= :now"), {"now": now})
        attempts = connection.execute(text("""
            INSERT INTO auth_limits (client_key, attempts, expires_at) VALUES (:key, 1, :end)
            ON CONFLICT (client_key) DO UPDATE SET attempts = attempts + 1
            RETURNING attempts, expires_at
        """), {"key": action + "/" + peer, "end": now + ATTEMPT_WINDOW}).one()
    if attempts.attempts > ATTEMPT_LIMIT:
        raise HTTPException(429, "Try again later.", headers={"Retry-After": str(attempts.expires_at - now)})


def session_response(identity, token, *, set_cookie):
    response = JSONResponse({"session": identity, "csrfToken": csrf_token(token)},
                            headers={"Cache-Control": "no-store"})
    if set_cookie:
        response.set_cookie(COOKIE, token, max_age=SESSION_TTL, path="/",
                            httponly=True, secure=True, samesite="lax")
    return response


def identity_for(engine, token):
    with engine.connect() as connection:
        row = connection.execute(text("""
            SELECT coalesce(u.role, 'visitor') AS role,
                   coalesce(u.display_name, s.visitor_name) AS name
            FROM sessions s LEFT JOIN users u ON u.id = s.user_id
            WHERE s.token_hash = :hash AND s.expires_at > :now
              AND (s.user_id IS NULL OR u.active = 1)
        """), {"hash": digest(token), "now": int(time.time())}).mappings().one_or_none()
    return dict(row) if row else None


def replace_session(engine, request, identity, *, user_id=None):
    now = int(time.time())
    old = cookie_token(request)
    token = secrets.token_urlsafe(32)
    with engine.begin() as connection:
        connection.execute(text("DELETE FROM sessions WHERE token_hash = :old OR expires_at <= :now"),
                           {"old": digest(old), "now": now})
        connection.execute(text("""
            INSERT INTO sessions (token_hash, user_id, visitor_name, expires_at)
            VALUES (:hash, :user, :visitor, :end)
        """), {"hash": digest(token), "user": user_id,
               "visitor": identity["name"] if user_id is None else None, "end": now + SESSION_TTL})
    return session_response(identity, token, set_cookie=True)


def create_app(data_dir=None):
    engine = open_database(data_dir)
    check_schema(engine)
    # Keep absent-account password checks comparable to failed checks on real accounts.
    dummy_hash = hasher.hash(secrets.token_urlsafe(32))

    @asynccontextmanager
    async def lifespan(_app):
        yield
        engine.dispose()

    app = FastAPI(title="Parsa's Gallery", lifespan=lifespan)
    app.add_middleware(AuthBodyLimit)

    @app.exception_handler(RequestValidationError)
    async def invalid_input(_request, _error):
        return JSONResponse({"detail": "Invalid request fields."}, status_code=422)

    @app.get("/api/health")
    def health():
        check_schema(engine)
        return {"status": "ok"}

    @app.get("/api/session")
    def session(request: Request):
        token = cookie_token(request)
        if token:
            return session_response(identity_for(engine, token), token, set_cookie=False)
        return session_response(None, secrets.token_urlsafe(32), set_cookie=True)

    @app.post("/api/auth/login", dependencies=[Depends(verify_csrf)])
    def login(credentials: Credentials, request: Request):
        check_rate(engine, request, "login")
        with engine.connect() as connection:
            user = connection.execute(text("""
                SELECT id, role, display_name, password_hash FROM users
                WHERE email = :email AND active = 1
            """), {"email": credentials.email}).mappings().one_or_none()
        try:
            hasher.verify(user["password_hash"] if user else dummy_hash, credentials.password)
        except VerifyMismatchError:
            raise HTTPException(401, "Invalid credentials.") from None
        if not user or user["role"] != credentials.role:
            raise HTTPException(401, "Invalid credentials.")
        return replace_session(engine, request, {"role": user["role"], "name": user["display_name"]},
                               user_id=user["id"])

    @app.post("/api/auth/visitor", dependencies=[Depends(verify_csrf)])
    def visitor(data: Visitor, request: Request):
        check_rate(engine, request, "visitor")
        return replace_session(engine, request, {"role": "visitor", "name": data.name})

    @app.post("/api/auth/logout", dependencies=[Depends(verify_csrf)])
    def logout(request: Request):
        with engine.begin() as connection:
            connection.execute(text("DELETE FROM sessions WHERE token_hash = :hash"),
                               {"hash": digest(cookie_token(request))})
        response = Response(status_code=204, headers={"Cache-Control": "no-store"})
        response.delete_cookie(COOKIE, path="/", secure=True, httponly=True, samesite="lax")
        return response

    return app
