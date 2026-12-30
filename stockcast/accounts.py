"""Optional local profiles. Guest data stays at the existing STOCKCAST_DB path."""

import hashlib
import secrets
import sqlite3
import time
from contextlib import closing
from threading import Lock

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field, SecretStr

from .storage import Store

COOKIE = "stockcast_session"
LIFETIME = 12 * 3600


class Credentials(BaseModel):
    model_config = ConfigDict(extra="forbid")
    username: str = Field(pattern=r"^[a-zA-Z0-9_.-]{3,32}$")
    password: SecretStr = Field(min_length=8, max_length=128)


def derive(password, salt):
    return hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=2**15,
        r=8,
        p=3,
        maxmem=64 * 1024**2,
        dklen=32,
    )


class Profiles:
    def __init__(self, guest: Store):
        self.guest = guest
        self.root = guest.path.with_name(guest.path.name + ".profiles")
        self.sessions = {}
        self.lock = Lock()
        self.signing_in = Lock()
        self.failures = []
        self.router = APIRouter(prefix="/api")
        self.router.get("/session")(self.session)
        self.router.post("/register", status_code=201)(self.register)
        self.router.post("/login")(self.login)
        self.router.post("/logout")(self.logout)

    def current(self, request):
        token = request.cookies.get(COOKIE)
        with self.lock:
            item = self.sessions.get(token)
            if item and item[0] > time.monotonic():
                return item[1], item[2]
            self.sessions.pop(token, None)
        return None, self.guest

    def workspace(self, request: Request):
        user, store = self.current(request)
        # A stale tab must not accidentally read, write or export the wrong workspace.
        expected = request.headers.get("X-StockCast-Workspace")
        if expected is None:
            expected = request.query_params.get("workspace")
        if expected is not None and expected != (f"user:{user}" if user else "guest"):
            raise HTTPException(401, "Workspace changed. Open the dashboard again.")
        return store

    def session(self, request: Request):
        return {"username": self.current(request)[0]}

    def register(self, data: Credentials, request: Request, response: Response):
        return self.authenticate(data, request, response, create=True)

    def login(self, data: Credentials, request: Request, response: Response):
        return self.authenticate(data, request, response, create=False)

    def authenticate(self, data, request, response, create):
        with self.signing_in:
            now = time.monotonic()
            self.failures = [t for t in self.failures if now - t < 60]
            if len(self.failures) >= 10:
                raise HTTPException(429, "Too many attempts. Try again in a minute.")
            self.root.mkdir(mode=0o700, parents=True, exist_ok=True)
            with closing(sqlite3.connect(self.root / "accounts.db")) as db, db:
                db.execute(
                    "CREATE TABLE IF NOT EXISTS users ("
                    "name TEXT PRIMARY KEY COLLATE NOCASE, salt BLOB, digest BLOB, "
                    "folder TEXT UNIQUE)"
                )
                row = db.execute(
                    "SELECT name,salt,digest,folder FROM users WHERE name=?",
                    (data.username,),
                ).fetchone()
                password = data.password.get_secret_value()
                if create:
                    if row:
                        raise HTTPException(
                            409, "That username is already in use on this computer."
                        )
                    name, salt, key = (
                        data.username,
                        secrets.token_bytes(16),
                        secrets.token_hex(16),
                    )
                    db.execute(
                        "INSERT INTO users VALUES (?,?,?,?)",
                        (name, salt, derive(password, salt), key),
                    )
                else:
                    name, salt, expected, key = row or (
                        None,
                        bytes(16),
                        bytes(32),
                        None,
                    )
                    if (
                        not secrets.compare_digest(derive(password, salt), expected)
                        or not row
                    ):
                        self.failures.append(now)
                        raise HTTPException(
                            401, "Check your local username and password."
                        )
                store = Store(self.root / (key + ".db"))

        token = secrets.token_urlsafe(32)
        with self.lock:
            self.sessions = {
                k: v
                for k, v in self.sessions.items()
                if v[0] > now and k != request.cookies.get(COOKIE)
            }
            self.sessions[token] = (now + LIFETIME, name, store)
        response.set_cookie(
            COOKIE,
            token,
            httponly=True,
            samesite="strict",
            path="/api",
            secure=request.url.scheme == "https",
        )
        return {"username": name}

    def logout(self, request: Request, response: Response):
        with self.lock:
            self.sessions.pop(request.cookies.get(COOKIE), None)
        response.delete_cookie(COOKIE, path="/api", httponly=True, samesite="strict")
        return {"username": None}
