"""Scheme A experiment: single SQLite authority (mirrors Host FORGE approach)."""
from __future__ import annotations

import sqlite3
import time
from pathlib import Path


SCHEMA = """
CREATE TABLE events_meta(k TEXT PRIMARY KEY, v TEXT);
CREATE TABLE gov(
  proposal_id TEXT PRIMARY KEY,
  status TEXT NOT NULL,
  body_hash TEXT NOT NULL,
  exec_status TEXT NOT NULL
);
"""


class SchemeA:
    name = "A_sqlite_ipc_facade"

    def __init__(self, path: Path):
        self.path = path
        self.conn = sqlite3.connect(str(path))
        self.conn.execute("PRAGMA journal_mode=WAL")
        self.conn.executescript(SCHEMA)
        self.conn.commit()
        self.writes = 0

    def propose(self, pid: str, body_hash: str) -> None:
        self.conn.execute(
            "INSERT INTO gov(proposal_id, status, body_hash, exec_status) VALUES(?,?,?,?)",
            (pid, "open", body_hash, "n/a"),
        )
        self.writes += 1
        self.conn.commit()

    def close(self, pid: str) -> None:
        self.conn.execute("BEGIN IMMEDIATE")
        cur = self.conn.execute(
            "UPDATE gov SET status='passed', exec_status='pending' WHERE proposal_id=? AND status='open'",
            (pid,),
        )
        if cur.rowcount != 1:
            self.conn.rollback()
            raise RuntimeError("close_conflict")
        self.writes += 1
        self.conn.commit()

    def execute(self, pid: str) -> None:
        self.conn.execute("BEGIN IMMEDIATE")
        cur = self.conn.execute(
            "UPDATE gov SET exec_status='executed' WHERE proposal_id=? AND status='passed' AND exec_status='pending'",
            (pid,),
        )
        if cur.rowcount != 1:
            self.conn.rollback()
            raise RuntimeError("exec_conflict")
        self.writes += 1
        self.conn.commit()

    def size_bytes(self) -> int:
        self.conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        return self.path.stat().st_size

    def close_db(self) -> None:
        self.conn.close()
