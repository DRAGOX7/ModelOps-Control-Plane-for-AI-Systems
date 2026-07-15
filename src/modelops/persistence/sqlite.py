"""SQLite coordination used by local single-node development."""

from __future__ import annotations

import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path
from threading import Lock


class SQLiteCoordinationRepository:
    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = Lock()
        with self._connect() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS coordination_locks (
                    lock_key TEXT PRIMARY KEY,
                    owner_id TEXT NOT NULL,
                    lease_expires_at TEXT NOT NULL
                )
                """
            )

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self.path, timeout=30)

    def acquire(self, *, lock_key: str, owner_id: str, lease_seconds: int) -> bool:
        now = datetime.now(timezone.utc)
        expires = (now + timedelta(seconds=lease_seconds)).isoformat()
        with self._lock, self._connect() as connection:
            row = connection.execute(
                "SELECT owner_id, lease_expires_at FROM coordination_locks WHERE lock_key=?",
                (lock_key,),
            ).fetchone()
            if row is not None and row[0] != owner_id and row[1] > now.isoformat():
                return False
            connection.execute(
                "INSERT INTO coordination_locks(lock_key, owner_id, lease_expires_at) "
                "VALUES (?, ?, ?) "
                "ON CONFLICT(lock_key) DO UPDATE SET owner_id=excluded.owner_id, "
                "lease_expires_at=excluded.lease_expires_at",
                (lock_key, owner_id, expires),
            )
        return True

    def release(self, *, lock_key: str, owner_id: str) -> None:
        with self._lock, self._connect() as connection:
            connection.execute(
                "DELETE FROM coordination_locks WHERE lock_key=? AND owner_id=?",
                (lock_key, owner_id),
            )

    def healthcheck(self) -> bool:
        with self._connect() as connection:
            connection.execute("SELECT 1").fetchone()
        return True
