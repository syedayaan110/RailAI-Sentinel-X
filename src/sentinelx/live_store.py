"""Small transactional state store for low-volume, on-demand tracking."""

import json
import logging
import os
import sqlite3
import time
from contextlib import closing, contextmanager
from pathlib import Path
from typing import TYPE_CHECKING

import httpx
from fastapi import HTTPException

from . import live_blob

if TYPE_CHECKING:
    from psycopg import Connection as PostgresConnection

logger = logging.getLogger(__name__)


def storage_mode() -> str:
    if os.getenv("RAILAI_DATABASE_URL"):
        return "shared"
    if os.getenv("VERCEL") and os.getenv("BLOB_READ_WRITE_TOKEN"):
        return "private-blob"
    return "temporary" if os.getenv("VERCEL") else "local"


class Store:
    def __init__(self, db, shared, now):
        self.db = db
        self.shared = shared
        self.now = now

    def execute(self, sql, *args):
        return self.db.execute(sql.replace("?", "%s") if self.shared else sql, args)

    def get(self, key: str, default=None):
        row = self.execute("SELECT value FROM railai_live WHERE id=?", key).fetchone()
        return json.loads(row[0]) if row else default

    def put(self, key: str, value, ttl: float | None = None) -> None:
        self.execute(
            "INSERT INTO railai_live(id,value,expiry) VALUES(?,?,?) "
            "ON CONFLICT(id) DO UPDATE SET value=excluded.value,expiry=excluded.expiry",
            key,
            json.dumps(value, allow_nan=False),
            self.now + ttl if ttl is not None else None,
        )


@contextmanager
def transaction():
    # Serialize short state changes only. No network requests to RailRadar under lock.
    db: sqlite3.Connection | PostgresConnection
    mode = storage_mode()
    shared = mode == "shared"
    try:
        if shared:
            import psycopg

            db = psycopg.connect(
                os.environ["RAILAI_DATABASE_URL"], connect_timeout=5, prepare_threshold=None
            )
        elif mode == "private-blob":
            db = sqlite3.connect(":memory:")
        else:
            default = "/tmp/railai" if os.getenv("VERCEL") else ".railai"
            folder = Path(os.getenv("RAILAI_STATE_DIR", default))
            folder.mkdir(mode=0o700, parents=True, exist_ok=True)
            db = sqlite3.connect(folder / "live.sqlite3", timeout=5)
        with closing(db), db:
            if shared:
                db.execute("SET LOCAL lock_timeout='5s'")
                db.execute("SELECT pg_advisory_xact_lock(76822019)")
            else:
                db.execute("BEGIN IMMEDIATE")
            state = Store(db, shared, time.time())
            state.execute(
                "CREATE TABLE IF NOT EXISTS railai_live "
                "(id TEXT PRIMARY KEY, value TEXT NOT NULL, expiry DOUBLE PRECISION)"
            )
            state.execute(
                "CREATE INDEX IF NOT EXISTS railai_expiry ON railai_live(expiry) "
                "WHERE expiry IS NOT NULL"
            )
            if mode == "private-blob" and isinstance(db, sqlite3.Connection):
                etag = live_blob.restore(db)
                before = db.total_changes
            state.execute("DELETE FROM railai_live WHERE expiry <= ?", state.now)
            yield state
            if mode == "private-blob" and isinstance(db, sqlite3.Connection):
                if db.total_changes != before:
                    live_blob.save(db, etag)
    except HTTPException:
        raise
    except Exception as exc:
        if isinstance(exc, httpx.HTTPStatusError):
            # Never log a storage URL, response body, token or passenger data.
            operation = "read" if exc.request.method == "GET" else "write"
            message = exc.response.text[:2048].lower()
            reason = next(
                (
                    term
                    for term in (
                        "suspended",
                        "blocked",
                        "quota",
                        "limit",
                        "bandwidth",
                        "not authorized",
                        "token",
                        "access denied",
                        "disabled",
                        "forbidden",
                        "conflict",
                    )
                    if term in message
                ),
                "unspecified",
            )
            logger.warning(
                "Tracking storage %s failed (HTTP %d, %s)",
                operation,
                exc.response.status_code,
                reason,
            )
        else:
            logger.warning("Tracking transaction failed (%s)", type(exc).__name__)
        raise HTTPException(
            503, "Live tracking storage is temporarily unavailable. Please try again later."
        ) from exc
