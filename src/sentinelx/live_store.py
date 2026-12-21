"""Small transactional state store for low-volume, on-demand tracking."""

import json
import os
import sqlite3
import time
from contextlib import closing, contextmanager
from pathlib import Path

from fastapi import HTTPException


def storage_mode():
    if os.getenv("RAILAI_DATABASE_URL"):
        return "shared"
    return "temporary" if os.getenv("VERCEL") else "local"


class Store:
    def __init__(self, db, shared, now):
        self.db = db
        self.shared = shared
        self.now = now

    def execute(self, sql, *args):
        return self.db.execute(sql.replace("?", "%s") if self.shared else sql, args)

    def get(self, key, default=None):
        row = self.execute("SELECT value FROM railai_live WHERE id=?", key).fetchone()
        return json.loads(row[0]) if row else default

    def put(self, key, value, ttl=None):
        self.execute(
            "INSERT INTO railai_live(id,value,expiry) VALUES(?,?,?) "
            "ON CONFLICT(id) DO UPDATE SET value=excluded.value,expiry=excluded.expiry",
            key,
            json.dumps(value, allow_nan=False),
            self.now + ttl if ttl else None,
        )


@contextmanager
def transaction():
    # Serialize short state changes only. No network requests to RailRadar under lock.
    shared = storage_mode() == "shared"
    try:
        if shared:
            import psycopg

            db = psycopg.connect(
                os.environ["RAILAI_DATABASE_URL"], connect_timeout=5, prepare_threshold=None
            )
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
            state.execute("DELETE FROM railai_live WHERE expiry <= ?", state.now)
            yield state
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(503, "Tracking state unavailable. Try again later.") from exc
