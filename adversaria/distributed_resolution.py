"""Distributed resolution tracking — Decision ID + Op ID + auth ref + idempotent apply.

Single-node SQLite is NOT a global transaction across forums/nodes.
"""
from __future__ import annotations

import json
import sqlite3
import time
import uuid
from pathlib import Path


class DistributedResolutionStore:
    def __init__(self, path: Path):
        self.conn = sqlite3.connect(str(path))
        self.conn.execute(
            """CREATE TABLE IF NOT EXISTS decisions(
                 decision_id TEXT PRIMARY KEY,
                 op_id TEXT UNIQUE NOT NULL,
                 forum_id TEXT NOT NULL,
                 auth_ref TEXT NOT NULL,
                 status TEXT NOT NULL,
                 effect_json TEXT,
                 created_at REAL NOT NULL,
                 updated_at REAL NOT NULL
               )"""
        )
        self.conn.execute(
            """CREATE TABLE IF NOT EXISTS outbox(
                 op_id TEXT PRIMARY KEY,
                 kind TEXT NOT NULL,
                 payload TEXT NOT NULL,
                 status TEXT NOT NULL,
                 created_at REAL NOT NULL
               )"""
        )
        self.conn.commit()

    def begin_decision(
        self, forum_id: str, auth_ref: str, *, decision_id: str | None = None, op_id: str | None = None
    ) -> dict:
        if auth_ref.startswith("hist:") or auth_ref.startswith("stale:"):
            raise PermissionError("stale_auth")
        did = decision_id or str(uuid.uuid4())
        oid = op_id or str(uuid.uuid4())
        now = time.time()
        try:
            self.conn.execute(
                "INSERT INTO decisions(decision_id, op_id, forum_id, auth_ref, status, effect_json, created_at, updated_at) "
                "VALUES(?,?,?,?,?,?,?,?)",
                (did, oid, forum_id, auth_ref, "pending", None, now, now),
            )
            self.conn.commit()
        except sqlite3.IntegrityError as e:
            raise PermissionError("duplicate_op_or_decision") from e
        return {"decision_id": did, "op_id": oid, "status": "pending"}

    def execute(self, decision_id: str, effect: dict) -> dict:
        self.conn.execute("BEGIN IMMEDIATE")
        try:
            row = self.conn.execute(
                "SELECT * FROM decisions WHERE decision_id=?", (decision_id,)
            ).fetchone()
            if not row:
                raise KeyError("missing")
            cols = [d[0] for d in self.conn.execute("PRAGMA table_info(decisions)").fetchall()]
            # row is tuple
            status = row[4]
            if status == "executed":
                raise PermissionError("already_executed")
            if status != "pending":
                raise PermissionError("bad_status")
            now = time.time()
            cur = self.conn.execute(
                "UPDATE decisions SET status='executed', effect_json=?, updated_at=? "
                "WHERE decision_id=? AND status='pending'",
                (json.dumps(effect, sort_keys=True), now, decision_id),
            )
            if cur.rowcount != 1:
                raise PermissionError("concurrent_execute")
            self.conn.commit()
            return {"decision_id": decision_id, "status": "executed", "effect": effect}
        except Exception:
            self.conn.rollback()
            raise

    def enqueue_external(self, kind: str, payload: dict, *, op_id: str | None = None) -> str:
        oid = op_id or str(uuid.uuid4())
        try:
            self.conn.execute(
                "INSERT INTO outbox(op_id, kind, payload, status, created_at) VALUES(?,?,?,?,?)",
                (oid, kind, json.dumps(payload, sort_keys=True), "pending", time.time()),
            )
            self.conn.commit()
        except sqlite3.IntegrityError:
            pass
        return oid

    def reconcile(self) -> dict:
        pending_dec = self.conn.execute(
            "SELECT COUNT(*) FROM decisions WHERE status='pending'"
        ).fetchone()[0]
        pending_ob = self.conn.execute(
            "SELECT COUNT(*) FROM outbox WHERE status='pending'"
        ).fetchone()[0]
        executed = self.conn.execute(
            "SELECT COUNT(*) FROM decisions WHERE status='executed'"
        ).fetchone()[0]
        return {
            "pending_decisions": pending_dec,
            "pending_outbox": pending_ob,
            "executed": executed,
            "note": "SQLite local ≠ cross-node atomicity",
        }
