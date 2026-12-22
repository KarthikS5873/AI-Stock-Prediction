import hashlib
import os
import secrets
import threading
import time
import uuid
from collections import deque
from datetime import timedelta

import httpx
import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.security import HTTPBearer
from pydantic import BaseModel, EmailStr, Field

from db import Investor, Login, db, engine, now

router = APIRouter(prefix="/auth")
supabase = os.getenv("SUPABASE_URL", "").rstrip("/")
key = os.getenv("SUPABASE_PUBLISHABLE_KEY") or os.getenv("SUPABASE_ANON_KEY")
if supabase and (not supabase.startswith("https://") or not key):
    raise RuntimeError("Configure HTTPS Supabase URL and publishable key")
if engine.dialect.name != "sqlite" and not supabase:
    raise RuntimeError("PostgreSQL requires Supabase Auth")
jwks_url = os.getenv("SUPABASE_JWKS_URL") if supabase else None
if jwks_url and jwks_url != supabase + "/auth/v1/.well-known/jwks.json":
    raise RuntimeError("JWKS must belong to the configured Supabase issuer")
jwks = jwt.PyJWKClient(jwks_url, timeout=8) if jwks_url else None


def verified_user(token, keys):
    try:
        signing_key = keys.get_signing_key_from_jwt(token)
        claims = jwt.decode(
            token,
            signing_key.key,
            algorithms=["ES256"],
            issuer=supabase + "/auth/v1",
            audience="authenticated",
            options={"require": ["exp", "sub", "email", "role"]},
        )
        if (
            claims["role"] != "authenticated"
            or not claims["email"]
            or claims.get("is_anonymous")
        ):
            raise ValueError("Expected a registered user")
        return {"id": str(uuid.UUID(claims["sub"])), "email": claims["email"]}
    except jwt.exceptions.PyJWKClientConnectionError:
        raise HTTPException(503, "Signing keys temporarily unavailable") from None
    except (jwt.PyJWTError, ValueError, TypeError):
        raise HTTPException(401, "Invalid or expired Supabase session") from None


hasher = PasswordHasher()
bearer = HTTPBearer(auto_error=False)
attempts = {}
lock = threading.Lock()


def limit(request: Request):
    ip = request.client.host
    with lock:
        t = time.monotonic()
        queue = attempts.setdefault(ip, deque())
        while queue and queue[0] < t - 60:
            queue.popleft()
        if len(queue) >= 15:
            raise HTTPException(429, "Please wait a minute before trying again.")
        queue.append(t)


def remote(path, body=None, token=None):
    headers = {"apikey": key}
    if token:
        headers["Authorization"] = "Bearer " + token
    try:
        r = httpx.request(
            "POST" if body is not None else "GET",
            supabase + "/auth/v1/" + path,
            json=body,
            headers=headers,
            timeout=10,
        )
        if r.status_code >= 500:
            raise HTTPException(503, "Authentication service unavailable")
        if not r.is_success:
            raise HTTPException(401, "Check your credentials or email confirmation.")
        return r.json() if r.content else {}
    except (httpx.HTTPError, ValueError):
        raise HTTPException(503, "Authentication service unavailable")


def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


def current(auth=Depends(bearer), s=Depends(db)):
    if auth:
        if supabase:
            data = (
                verified_user(auth.credentials, jwks)
                if jwks
                else remote("user", token=auth.credentials)
            )
            u = s.get(Investor, data["id"])
            if not u:
                from sqlalchemy.dialects.postgresql import insert

                # Concurrent first requests can arrive before profile creation commits.
                create = insert(Investor).values(
                    id=data["id"],
                    email=data["email"],
                    name=data["email"].split("@")[0][:80],
                )
                s.execute(create.on_conflict_do_nothing(index_elements=["id"]))
                s.commit()
                u = s.get(Investor, data["id"])
            return u
        login = (
            s.query(Login)
            .filter(Login.digest == digest(auth.credentials), Login.expires > now())
            .first()
        )
        if login:
            return s.get(Investor, login.investor_id)
    raise HTTPException(401, "Please sign in again.")


class Credentials(BaseModel):
    email: EmailStr
    password: str = Field(min_length=10, max_length=128)


@router.post("/register", dependencies=[Depends(limit)], status_code=201)
def register(body: Credentials, s=Depends(db)):
    if supabase:
        result = remote("signup", body.model_dump())
        return {"token": result.get("access_token")}
    email = body.email.lower()
    if s.query(Investor).filter_by(email=email).first():
        raise HTTPException(409, "Email already registered")
    u = Investor(
        email=email, name=email.split("@")[0], password_hash=hasher.hash(body.password)
    )
    s.add(u)
    s.flush()
    return issue(s, u)


def issue(s, u):
    token = secrets.token_urlsafe(40)
    s.add(
        Login(
            investor_id=u.id, digest=digest(token), expires=now() + timedelta(hours=8)
        )
    )
    s.commit()
    return {"token": token}


@router.post("/login", dependencies=[Depends(limit)])
def login(body: Credentials, s=Depends(db)):
    if supabase:
        return {
            "token": remote("token?grant_type=password", body.model_dump())[
                "access_token"
            ]
        }
    u = s.query(Investor).filter_by(email=body.email.lower()).first()
    try:
        if u and u.password_hash and hasher.verify(u.password_hash, body.password):
            return issue(s, u)
    except VerifyMismatchError:
        pass
    raise HTTPException(401, "Check your email and password.")


@router.post("/logout", status_code=204)
def logout(u=Depends(current), auth=Depends(bearer), s=Depends(db)):
    if supabase:
        remote("logout", {}, auth.credentials)
    else:
        s.query(Login).filter_by(digest=digest(auth.credentials)).delete()
        s.commit()
    return Response(status_code=204)
