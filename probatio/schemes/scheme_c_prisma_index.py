"""Scheme C experiment: SQLite index + optional Prisma seal for proposal body artifact."""
from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

PRISMA_BRIDGE = Path.home() / "Veltrix-Veritas/environments/prisma-sovereign-57c5aa9/target/debug/prisma-bridge"
EVOLUTIO_SRC = Path.home() / "Veltrix-Evolutio-Core/src"


class SchemeC:
    name = "C_prisma_index"

    def __init__(self, path: Path):
        self.path = path
        self.dir = path.parent
        self.conn = sqlite3.connect(str(path))
        self.conn.execute(
            "CREATE TABLE gov(proposal_id TEXT PRIMARY KEY, status TEXT, body_hash TEXT, exec_status TEXT, prisma_ref TEXT)"
        )
        self.conn.commit()
        self.writes = 0
        self.prisma_live = PRISMA_BRIDGE.is_file()
        self._client = None
        if self.prisma_live:
            sys.path.insert(0, str(EVOLUTIO_SRC))
            from evolutio.prisma_client import PrismaClient

            self._client = PrismaClient(bridge=PRISMA_BRIDGE)

    def propose(self, pid: str, body_hash: str, body: bytes | None = None) -> None:
        prisma_ref = None
        if self._client is not None and body is not None:
            container = self.dir / f"{pid}.prsm.bin"
            pw = "probatio-test-only"
            self._client.create(container, password=pw, kdf="test-only")
            oid = self._client.import_bytes(
                container, pw, "public", pid, body, self.dir / "tmp"
            )
            prisma_ref = json.dumps({"container": str(container), "object_id": oid, "freeze": "57c5aa9"})
            self.writes += 2
        self.conn.execute(
            "INSERT INTO gov(proposal_id, status, body_hash, exec_status, prisma_ref) VALUES(?,?,?,?,?)",
            (pid, "open", body_hash, "n/a", prisma_ref),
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
        total = self.path.stat().st_size
        for p in self.dir.glob("*.prsm.bin"):
            total += p.stat().st_size
        return total

    def close_db(self) -> None:
        self.conn.close()
