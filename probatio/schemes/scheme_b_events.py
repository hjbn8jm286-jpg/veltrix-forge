"""Scheme B experiment: append-only governance event log + materialized projection."""
from __future__ import annotations

import hashlib
import json
import sqlite3
from pathlib import Path


class SchemeB:
    name = "B_event_sourced"

    def __init__(self, path: Path):
        self.path = path
        self.conn = sqlite3.connect(str(path))
        self.conn.executescript(
            """
            CREATE TABLE log(
              seq INTEGER PRIMARY KEY AUTOINCREMENT,
              event_type TEXT NOT NULL,
              payload TEXT NOT NULL,
              prev_hash TEXT NOT NULL,
              entry_hash TEXT NOT NULL
            );
            CREATE TABLE proj(
              proposal_id TEXT PRIMARY KEY,
              status TEXT NOT NULL,
              body_hash TEXT NOT NULL,
              exec_status TEXT NOT NULL
            );
            """
        )
        self.conn.commit()
        self.writes = 0
        self._prev = "0" * 64

    def _append(self, event_type: str, payload: dict) -> None:
        raw = json.dumps({"type": event_type, "payload": payload, "prev": self._prev}, sort_keys=True)
        entry_hash = hashlib.sha256(raw.encode()).hexdigest()
        self.conn.execute(
            "INSERT INTO log(event_type, payload, prev_hash, entry_hash) VALUES(?,?,?,?)",
            (event_type, json.dumps(payload, sort_keys=True), self._prev, entry_hash),
        )
        self._prev = entry_hash
        self.writes += 1

    def propose(self, pid: str, body_hash: str) -> None:
        self.conn.execute("BEGIN IMMEDIATE")
        self._append("propose", {"pid": pid, "body_hash": body_hash})
        self.conn.execute(
            "INSERT INTO proj(proposal_id, status, body_hash, exec_status) VALUES(?,?,?,?)",
            (pid, "open", body_hash, "n/a"),
        )
        self.conn.commit()

    def close(self, pid: str) -> None:
        self.conn.execute("BEGIN IMMEDIATE")
        cur = self.conn.execute(
            "UPDATE proj SET status='passed', exec_status='pending' WHERE proposal_id=? AND status='open'",
            (pid,),
        )
        if cur.rowcount != 1:
            self.conn.rollback()
            raise RuntimeError("close_conflict")
        self._append("close", {"pid": pid})
        self.conn.commit()

    def execute(self, pid: str) -> None:
        self.conn.execute("BEGIN IMMEDIATE")
        cur = self.conn.execute(
            "UPDATE proj SET exec_status='executed' WHERE proposal_id=? AND status='passed' AND exec_status='pending'",
            (pid,),
        )
        if cur.rowcount != 1:
            self.conn.rollback()
            raise RuntimeError("exec_conflict")
        self._append("execute", {"pid": pid})
        self.conn.commit()

    def rebuild_projection(self) -> dict[str, dict]:
        """Replay log to rebuild projection — audit integrity check."""
        rows = self.conn.execute(
            "SELECT event_type, payload, prev_hash, entry_hash FROM log ORDER BY seq"
        ).fetchall()
        prev = "0" * 64
        proj: dict[str, dict] = {}
        for et, payload, ph, eh in rows:
            raw = json.dumps({"type": et, "payload": json.loads(payload), "prev": ph}, sort_keys=True)
            # chain check uses stored prev_hash
            if ph != prev:
                raise RuntimeError("chain_break")
            calc = hashlib.sha256(
                json.dumps({"type": et, "payload": json.loads(payload), "prev": prev}, sort_keys=True).encode()
            ).hexdigest()
            if calc != eh:
                raise RuntimeError("hash_mismatch")
            p = json.loads(payload)
            if et == "propose":
                proj[p["pid"]] = {"status": "open", "body_hash": p["body_hash"], "exec_status": "n/a"}
            elif et == "close":
                proj[p["pid"]]["status"] = "passed"
                proj[p["pid"]]["exec_status"] = "pending"
            elif et == "execute":
                proj[p["pid"]]["exec_status"] = "executed"
            prev = eh
        return proj

    def size_bytes(self) -> int:
        return self.path.stat().st_size

    def close_db(self) -> None:
        self.conn.close()
