"""SQLite transactions, profiles and opaque session tokens."""

import hashlib
import os
import secrets
import sqlite3
import time
from contextlib import contextmanager
from contextvars import ContextVar
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

from .config import settings
from .persistence import FirestoreBackend, SnapshotStore

DB = settings.db
cloud = None
user = ContextVar[int]("user")
principal = ContextVar[int]("principal")
workspace = ContextVar("workspace", default="")
thread = ContextVar("thread", default="")
active = ContextVar("connection", default=None)
CENTRES = {
    "Bengaluru": (12.972, 77.595),
    "Chennai": (13.083, 80.271),
    "Delhi": (28.614, 77.209),
    "Pune": (18.52, 73.857),
    "Mumbai": (19.076, 72.878),
    "Hyderabad": (17.385, 78.487),
}
Diet = Literal["veg", "jain", "eggetarian", "nonveg"]
ALLERGENS = {"egg", "gluten", "tree_nut", "dairy", "shellfish", "peanut", "soy"}


def exclusions(values):
    result = set()
    for value in values:
        key = (
            value.strip().lower().replace(" ", "_").replace("-", "_").removesuffix("s")
        )
        key = {"milk": "dairy", "soya": "soy", "groundnut": "peanut"}.get(key, key)
        if key == "nut":
            result.update(["peanut", "tree_nut"])
        elif key in ALLERGENS:
            result.add(key)
        else:
            raise ValueError(
                "Unsupported allergen. Only the seven menu labels are available."
            )
    return sorted(result)


class Profile(BaseModel):
    diet: Diet = "veg"
    city: str = "Bengaluru"
    address: str = Field("City centre", min_length=1, max_length=180)
    lat: float | None = Field(None, ge=-90, le=90)
    lng: float | None = Field(None, ge=-180, le=180)
    budget: int = Field(500, ge=1, le=100000)
    allergens: list[str] = Field(default_factory=list, max_length=20)

    @field_validator("city")
    @classmethod
    def city_name(cls, v):
        city = (
            v.strip()
            .title()
            .replace("Bangalore", "Bengaluru")
            .replace("New Delhi", "Delhi")
        )
        if city not in CENTRES:
            raise ValueError("City outside delivery area")
        return city

    @model_validator(mode="after")
    def validate_profile(self):
        self.allergens = exclusions(self.allergens)
        if (self.lat is None) != (self.lng is None):
            raise ValueError("Provide both coordinates or neither")
        return self


@contextmanager
def db(write=False):
    # A whole chat turn runs inside one transaction in a worker. Its local tools
    # share the snapshot, so a failed multi-item request never commits a prefix.
    if active.get() is not None:
        yield active.get()
        return
    if cloud is not None:
        with cloud.connection(write) as con:
            yield con
        return
    con = sqlite3.connect(DB, timeout=5, check_same_thread=False)
    con.row_factory = sqlite3.Row
    try:
        with con:
            con.execute("PRAGMA foreign_keys=ON")
            con.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            yield con
    finally:
        con.close()


def init():
    global cloud
    if settings.database and cloud is None:
        cloud = SnapshotStore(FirestoreBackend(settings.project, settings.database))
    with db(True) as con:
        con.executescript("""
        PRAGMA journal_mode=WAL;
        CREATE TABLE IF NOT EXISTS users(
          id INTEGER PRIMARY KEY, email TEXT UNIQUE, salt BLOB, password BLOB,
          profile TEXT NOT NULL, cart TEXT DEFAULT '{}', preview TEXT, chat TEXT DEFAULT '{}');
        CREATE TABLE IF NOT EXISTS sessions(
          digest BLOB PRIMARY KEY, uid INTEGER REFERENCES users, expires REAL);
        CREATE TABLE IF NOT EXISTS orders(
          id TEXT PRIMARY KEY, uid INTEGER REFERENCES users, created REAL,
          snapshot TEXT, destination TEXT, cancelled INTEGER DEFAULT 0);
        CREATE INDEX IF NOT EXISTS history ON orders(uid,created);
        CREATE INDEX IF NOT EXISTS expiry ON sessions(expires);
        CREATE TABLE IF NOT EXISTS workspaces(
          id TEXT PRIMARY KEY, name TEXT NOT NULL, owner INTEGER NOT NULL REFERENCES users);
        CREATE TABLE IF NOT EXISTS memberships(
          wid TEXT REFERENCES workspaces, principal INTEGER REFERENCES users,
          seat INTEGER UNIQUE NOT NULL REFERENCES users, member TEXT NOT NULL UNIQUE,
          PRIMARY KEY(wid,principal));
        CREATE INDEX IF NOT EXISTS by_account ON memberships(principal);
        CREATE TABLE IF NOT EXISTS invites(
          digest BLOB PRIMARY KEY,wid TEXT NOT NULL REFERENCES workspaces,expires REAL NOT NULL);
        CREATE TABLE IF NOT EXISTS shared(
          wid TEXT REFERENCES workspaces,dish TEXT, PRIMARY KEY(wid,dish));
        CREATE TABLE IF NOT EXISTS workspace_items(
          wid TEXT REFERENCES workspaces,member INTEGER REFERENCES users,
          dish TEXT,quantity INTEGER NOT NULL CHECK(quantity BETWEEN 1 AND 99),
          PRIMARY KEY(wid,member,dish));
        CREATE INDEX IF NOT EXISTS workspace_items_by_space ON workspace_items(wid);
        CREATE TABLE IF NOT EXISTS group_drafts(
          digest BLOB PRIMARY KEY, host INTEGER NOT NULL UNIQUE REFERENCES users,
          expires REAL NOT NULL, version INTEGER NOT NULL DEFAULT 0);
        CREATE TABLE IF NOT EXISTS contributions(
          draft BLOB REFERENCES group_drafts(digest) ON DELETE CASCADE,
          contributor INTEGER REFERENCES users, items TEXT NOT NULL,
          PRIMARY KEY(draft,contributor));
        CREATE TABLE IF NOT EXISTS conversations(
          seat INTEGER REFERENCES users, thread TEXT, data TEXT, updated REAL,
          PRIMARY KEY(seat,thread));
        CREATE TABLE IF NOT EXISTS turns(
          seat INTEGER REFERENCES users, thread TEXT, nonce TEXT, input_hash BLOB,
          response TEXT, created REAL, PRIMARY KEY(seat,thread,nonce));
        CREATE INDEX IF NOT EXISTS turn_expiry ON turns(created);
        """)
        if "limits" not in {r["name"] for r in con.execute("PRAGMA table_info(users)")}:
            con.execute(
                "ALTER TABLE users ADD COLUMN limits TEXT NOT NULL DEFAULT '{}'"
            )
        if "revision" not in {
            r["name"] for r in con.execute("PRAGMA table_info(users)")
        }:
            con.execute(
                "ALTER TABLE users ADD COLUMN revision INTEGER NOT NULL DEFAULT 0"
            )


def account(con):
    return con.execute("SELECT * FROM users WHERE id=?", (user.get(),)).fetchone()


def resolve(con, uid, wid):
    if not wid:
        return uid
    row = con.execute(
        "SELECT seat FROM memberships WHERE wid=? AND principal=?", (wid, uid)
    ).fetchone()
    return row[0] if row else None


def conversation(con):
    row = con.execute(
        "SELECT data FROM conversations WHERE seat=? AND thread=?",
        (user.get(), thread.get()),
    ).fetchone()
    return row[0] if row else "{}"


def save_chat(con, data):
    con.execute(
        "INSERT OR REPLACE INTO conversations VALUES(?,?,?,?)",
        (user.get(), thread.get(), data, time.time()),
    )


def digest(token):
    return hashlib.sha256(token.encode()).digest()


def issue(con, uid):
    token = secrets.token_urlsafe(32)
    con.execute("DELETE FROM sessions WHERE expires<=?", (time.time(),))
    con.execute(
        "INSERT INTO sessions VALUES (?,?,?)",
        (digest(token), uid, time.time() + 86400 * 7),
    )
    return token


def identify(token):
    with db() as con:
        row = con.execute(
            "SELECT uid FROM sessions WHERE digest=? AND expires>?",
            (digest(token), time.time()),
        ).fetchone()
        return row[0] if row else None


def derive(password, salt):
    return hashlib.scrypt(
        password.encode(), salt=salt, n=2**15, r=8, p=3, maxmem=67108864
    )


def create(profile, email=None, password=None):
    salt = os.urandom(16)
    key = derive(password, salt) if password else None
    with db(True) as con:
        uid = con.execute(
            "INSERT INTO users(email,salt,password,profile) VALUES(?,?,?,?)",
            (email, salt, key, profile.model_dump_json()),
        ).lastrowid
        return issue(con, uid)


def login(email, password):
    with db() as con:
        row = con.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
    key = derive(password, row["salt"] if row else bytes(16))
    if not row or not secrets.compare_digest(key, row["password"]):
        raise ValueError("Incorrect email or password.")
    with db(True) as con:
        return issue(con, row["id"])
