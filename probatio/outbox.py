"""Cross-service transaction sketch: durable outbox + idempotent op IDs.

SQLite rollback cannot undo Prisma/VHub/Mail side effects — callers must use
persistent operation IDs and reconcile.
"""
from __future__ import annotations

import json
import sqlite3
import time
import uuid
from pathlib import Path


class Outbox:
    def __init__(self, path: Path):
        self.conn = sqlite3.connect(str(path))
        self.conn.execute(
            """CREATE TABLE IF NOT EXISTS outbox(
                 op_id TEXT PRIMARY KEY,
                 kind TEXT NOT NULL,
                 payload TEXT NOT NULL,
                 status TEXT NOT NULL,
                 attempts INTEGER NOT NULL,
                 created_at REAL NOT NULL,
                 updated_at REAL NOT NULL
               )"""
        )
        self.conn.commit()

    def enqueue(self, kind: str, payload: dict, *, op_id: str | None = None) -> str:
        oid = op_id or str(uuid.uuid4())
        now = time.time()
        try:
            self.conn.execute(
                "INSERT INTO outbox(op_id, kind, payload, status, attempts, created_at, updated_at) VALUES(?,?,?,?,0,?,?)",
                (oid, kind, json.dumps(payload, sort_keys=True), "pending", now, now),
            )
            self.conn.commit()
        except sqlite3.IntegrityError:
            # idempotent enqueue
            pass
        return oid

    def mark(self, op_id: str, status: str) -> None:
        self.conn.execute(
            "UPDATE outbox SET status=?, attempts=attempts+1, updated_at=? WHERE op_id=?",
            (status, time.time(), op_id),
        )
        self.conn.commit()

    def pending(self) -> list[dict]:
        rows = self.conn.execute(
            "SELECT op_id, kind, payload, status, attempts FROM outbox WHERE status='pending'"
        ).fetchall()
        return [
            {"op_id": r[0], "kind": r[1], "payload": json.loads(r[2]), "status": r[3], "attempts": r[4]}
            for r in rows
        ]
