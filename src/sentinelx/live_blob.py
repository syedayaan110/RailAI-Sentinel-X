"""Small private state snapshots. An ETag mismatch aborts the transaction."""

import json
import os
import re
import sqlite3

import httpx

MAX_BYTES = 4_000_000


def endpoint() -> tuple[str, str, str]:
    token = os.environ["BLOB_READ_WRITE_TOKEN"]
    match = re.fullmatch(r"vercel_blob_rw_([a-zA-Z0-9]+)_[a-zA-Z0-9_-]+", token)
    if not match:
        raise ValueError("Invalid store configuration")
    scope = "production" if os.getenv("VERCEL_ENV") == "production" else "preview"
    return match[1].lower(), f"railai/{scope}/live-v1.json", "Bearer " + token


def restore(db: sqlite3.Connection) -> str | None:
    store, path, auth = endpoint()
    response = httpx.get(
        f"https://{store}.private.blob.vercel-storage.com/{path}?cache=0",
        # Compressed representations can have a weak or rewritten ETag. The
        # conditional PUT must refer to the original, uncompressed snapshot.
        headers={"Authorization": auth, "Accept-Encoding": "identity", "Cache-Control": "no-cache"},
        timeout=6,
        follow_redirects=False,
    )
    if response.status_code == 404:
        return None
    response.raise_for_status()
    etag = response.headers.get("etag")
    if not etag or len(response.content) > MAX_BYTES:
        raise ValueError("Unreadable snapshot")
    if etag.startswith("W/"):
        # Never turn a weak ETag into permission to overwrite a different revision.
        # Only use the canonical tag if it identifies the same underlying snapshot.
        metadata = httpx.get(
            "https://vercel.com/api/blob",
            params={"url": path},
            headers={"Authorization": auth, "x-api-version": "13"},
            timeout=6,
            follow_redirects=False,
        )
        metadata.raise_for_status()
        details = metadata.json()
        if details.get("pathname") != path or details.get("etag") != etag[2:]:
            raise ValueError("Snapshot changed during read")
        etag = details["etag"]
    snapshot = response.json()
    if snapshot["version"] != 1 or not isinstance(snapshot["rows"], list):
        raise ValueError("Unknown snapshot")
    db.executemany("INSERT INTO railai_live(id,value,expiry) VALUES (?,?,?)", snapshot["rows"])
    return etag


def save(db: sqlite3.Connection, etag: str | None) -> None:
    store, path, auth = endpoint()
    rows = db.execute("SELECT id,value,expiry FROM railai_live ORDER BY id").fetchall()
    raw = json.dumps({"version": 1, "rows": rows}, allow_nan=False, separators=(",", ":")).encode()
    if len(raw) > MAX_BYTES:
        raise ValueError("Snapshot capacity reached")
    # Match Vercel Blob v13 PUT semantics. A missing key must never overwrite a concurrent create.
    headers = {
        "Authorization": auth,
        "x-api-version": "13",
        "x-vercel-blob-access": "private",
        "x-add-random-suffix": "0",
        "x-content-type": "application/json",
        "x-allow-overwrite": "1" if etag else "0",
    }
    if etag:
        headers["x-if-match"] = etag
    reply = httpx.put(
        "https://vercel.com/api/blob/",
        params={"pathname": path},
        headers=headers,
        content=raw,
        timeout=8,
        follow_redirects=False,
    )
    reply.raise_for_status()
    if reply.json().get("pathname") != path or not reply.json().get("etag"):
        raise ValueError("Unconfirmed storage write")
