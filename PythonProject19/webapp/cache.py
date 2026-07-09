from __future__ import annotations

import hashlib
import json
import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator


BASE_DIR = Path(__file__).resolve().parent
DEFAULT_DB_PATH = BASE_DIR / "llm_cache.sqlite3"


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS llm_cache (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id TEXT NOT NULL,
    service_name TEXT NOT NULL,
    input_hash TEXT NOT NULL,
    prompt_text TEXT NOT NULL,
    response_text TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(user_id, service_name, input_hash)
);

CREATE INDEX IF NOT EXISTS idx_llm_cache_lookup
ON llm_cache(user_id, service_name, input_hash);
"""


def get_db_path() -> Path:
    configured_path = os.getenv("CACHE_DB_PATH", "").strip()
    if not configured_path:
        return DEFAULT_DB_PATH

    db_path = Path(configured_path)
    if db_path.is_absolute():
        return db_path
    return BASE_DIR / db_path


@contextmanager
def connect(db_path: str | Path | None = None) -> Iterator[sqlite3.Connection]:
    path = Path(db_path) if db_path else get_db_path()
    path.parent.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(path)
    connection.row_factory = sqlite3.Row
    try:
        connection.executescript(SCHEMA_SQL)
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def make_input_hash(payload: Any) -> str:
    if isinstance(payload, bytes):
        normalized = payload
    elif isinstance(payload, str):
        normalized = payload.encode("utf-8")
    else:
        normalized = json.dumps(
            payload,
            ensure_ascii=False,
            sort_keys=True,
            default=str,
            separators=(",", ":"),
        ).encode("utf-8")

    return hashlib.sha256(normalized).hexdigest()


def get_llm_cache(
    user_id: int | str,
    service_name: str,
    input_hash: str,
    db_path: str | Path | None = None,
) -> dict[str, Any]:
    with connect(db_path) as connection:
        row = connection.execute(
            """
            SELECT user_id, service_name, input_hash, prompt_text, response_text,
                   created_at, updated_at
            FROM llm_cache
            WHERE user_id = ? AND service_name = ? AND input_hash = ?
            """,
            (str(user_id), service_name, input_hash),
        ).fetchone()

    if row is None:
        return {
            "cache_hit": False,
            "user_id": str(user_id),
            "service_name": service_name,
            "input_hash": input_hash,
            "prompt_text": None,
            "response_text": None,
            "created_at": None,
            "updated_at": None,
        }

    return {
        "cache_hit": True,
        "user_id": row["user_id"],
        "service_name": row["service_name"],
        "input_hash": row["input_hash"],
        "prompt_text": row["prompt_text"],
        "response_text": row["response_text"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


def set_llm_cache(
    user_id: int | str,
    service_name: str,
    input_hash: str,
    prompt_text: str,
    response_text: str,
    db_path: str | Path | None = None,
) -> dict[str, Any]:
    with connect(db_path) as connection:
        connection.execute(
            """
            INSERT INTO llm_cache (
                user_id, service_name, input_hash, prompt_text, response_text
            )
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(user_id, service_name, input_hash)
            DO UPDATE SET
                prompt_text = excluded.prompt_text,
                response_text = excluded.response_text,
                updated_at = datetime('now')
            """,
            (str(user_id), service_name, input_hash, prompt_text, response_text),
        )

    cached = get_llm_cache(user_id, service_name, input_hash, db_path)
    cached["cache_hit"] = False
    return cached
