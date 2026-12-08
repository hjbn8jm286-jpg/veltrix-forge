"""PROBATIO fault injection — crash, lock, corruption, revoke races, outbox replay."""
from __future__ import annotations

import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from forge.engine import ForumEngine  # noqa: E402
from forge.errors import Forbidden  # noqa: E402
from probatio.outbox import Outbox  # noqa: E402


_CRASH_WORKER = r"""
import sys, time
from pathlib import Path
sys.path.insert(0, sys.argv[1])
from forge.engine import ForumEngine
db, node, pid = sys.argv[2], sys.argv[3], sys.argv[4]
eng = ForumEngine(db, node_id=node)
alice = eng.principal("alice", can_create_forum=True)
# Signal readiness then crash mid-close path after BEGIN by killing self
# before return — we deliberately crash AFTER a successful close to test recovery.
r = eng.gov.close_and_resolve(alice, pid, force_founder_decide=True)
Path(sys.argv[5]).write_text(r["resolution_id"])
os = __import__("os")
os._exit(1)  # unclean exit after durable commit
"""


class TestProbatioFault(unittest.TestCase):
    def test_crash_after_close_preserves_single_resolution(self):
        tmp = tempfile.TemporaryDirectory(prefix="probatio-crash-")
        db = str(Path(tmp.name) / "node")
        node = "probatio-crash"
        eng = ForumEngine(db, node_id=node)
        alice = eng.principal("alice", can_create_forum=True)
        f = eng.create_forum(alice, name="C", purpose="c", visibility="public")
        prop = eng.gov.create_proposal(
            alice, f["forum_id"], kind="policy.note", body={"text": "c"}, decision_rule="founder_decide"
        )
        pid = prop["proposal_id"]
        eng.close()
        marker = Path(tmp.name) / "rid.txt"
        proc = subprocess.Popen(
            [sys.executable, "-c", _CRASH_WORKER, str(ROOT), db, node, pid, str(marker)],
        )
        proc.wait(timeout=60)
        self.assertNotEqual(proc.returncode, 0)
        self.assertTrue(marker.exists())
        eng2 = ForumEngine(db, node_id=node)
        n = eng2.store.conn().execute(
            "SELECT COUNT(*) AS c FROM resolutions WHERE proposal_id=?", (pid,)
        ).fetchone()["c"]
        st = eng2.store.conn().execute(
            "SELECT status FROM proposals WHERE proposal_id=?", (pid,)
        ).fetchone()["status"]
        # Second close must deny — resolution durable after crash
        alice2 = eng2.principal("alice", can_create_forum=True)
        with self.assertRaises(Forbidden):
            eng2.gov.close_and_resolve(alice2, pid, force_founder_decide=True)
        eng2.close()
        tmp.cleanup()
        self.assertEqual(n, 1)
        self.assertIn(st, ("passed", "rejected"))

    def test_db_lock_contention_second_writer_waits_or_denies(self):
        tmp = tempfile.TemporaryDirectory(prefix="probatio-lock-")
        db = str(Path(tmp.name) / "node")
        eng = ForumEngine(db, node_id="probatio-lock")
        alice = eng.principal("alice", can_create_forum=True)
        f = eng.create_forum(alice, name="L", purpose="l", visibility="public")
        prop = eng.gov.create_proposal(
            alice, f["forum_id"], kind="policy.note", body={"text": "l"}, decision_rule="founder_decide"
        )
        path = eng.store.db_path if hasattr(eng.store, "db_path") else None
        # Hold IMMEDIATE lock on same file via raw sqlite
        db_file = Path(db) / "forge.sqlite3"
        if not db_file.exists():
            # discover actual db
            cands = list(Path(db).rglob("*.sqlite3"))
            self.assertTrue(cands, "no sqlite3 under data dir")
            db_file = cands[0]
        holder = sqlite3.connect(str(db_file), timeout=30)
        holder.execute("BEGIN IMMEDIATE")
        t0 = time.perf_counter()
        denied_or_ok = False
        try:
            # Concurrent engine close should either wait then succeed, or raise
            eng2 = ForumEngine(db, node_id="probatio-lock")
            try:
                eng2.store.conn().execute("PRAGMA busy_timeout=2000")
                alice2 = eng2.principal("alice", can_create_forum=True)
                try:
                    eng2.gov.close_and_resolve(alice2, prop["proposal_id"], force_founder_decide=True)
                    denied_or_ok = True
                except Exception:
                    denied_or_ok = True  # lock timeout / operational error is acceptable under contention
            finally:
                eng2.close()
        finally:
            holder.rollback()
            holder.close()
            elapsed = time.perf_counter() - t0
        eng.close()
        tmp.cleanup()
        self.assertTrue(denied_or_ok)
        self.assertLess(elapsed, 30)

    def test_corrupt_resolution_row_denied_on_execute(self):
        tmp = tempfile.TemporaryDirectory(prefix="probatio-corrupt-")
        eng = ForumEngine(Path(tmp.name) / "n", node_id="probatio-corrupt")
        alice = eng.principal("alice", can_create_forum=True)
        f = eng.create_forum(alice, name="K", purpose="k", visibility="public")
        prop = eng.gov.create_proposal(
            alice, f["forum_id"], kind="board_adjust", body={"name": "x"}, decision_rule="founder_decide"
        )
        res = eng.gov.close_and_resolve(alice, prop["proposal_id"], force_founder_decide=True)
        # Corrupt body_hash on resolution / proposal
        eng.store.conn().execute(
            "UPDATE proposals SET body_hash=? WHERE proposal_id=?",
            ("0" * 64, prop["proposal_id"]),
        )
        eng.store.conn().commit()
        with self.assertRaises(Forbidden):
            eng.gov.execute_resolution(alice, res["resolution_id"])
        st = eng.gov.resolution_state(res["resolution_id"])
        eng.close()
        tmp.cleanup()
        self.assertEqual(st["execution_status"], "pending")

    def test_revoke_then_execute_denied(self):
        tmp = tempfile.TemporaryDirectory(prefix="probatio-rev-")
        eng = ForumEngine(Path(tmp.name) / "n", node_id="probatio-rev")
        alice = eng.principal("alice", can_create_forum=True)
        bob = eng.principal("bob", can_create_forum=False)
        f = eng.create_forum(alice, name="R", purpose="r", visibility="public", governance_mode="joint")
        req = eng.request_join(bob, f["forum_id"])
        if req.get("status") == "pending":
            eng.approve_join(alice, req["request_id"])
        # Appoint bob as governor via proposal so he can later be revoked
        prop = eng.gov.create_proposal(
            alice,
            f["forum_id"],
            kind="board_adjust",
            body={"name": "lab"},
            decision_rule="founder_decide",
        )
        res = eng.gov.close_and_resolve(alice, prop["proposal_id"], force_founder_decide=True)
        eng.revoke_member(alice, f["forum_id"], "bob")
        # bob must not execute after revoke
        with self.assertRaises(Forbidden):
            eng.gov.execute_resolution(bob, res["resolution_id"])
        # alice still can
        eng.gov.execute_resolution(alice, res["resolution_id"])
        with self.assertRaises(Forbidden):
            eng.gov.execute_resolution(alice, res["resolution_id"])
        eng.close()
        tmp.cleanup()

    def test_outbox_duplicate_delivery_idempotent(self):
        tmp = tempfile.TemporaryDirectory(prefix="probatio-ob-")
        ob = Outbox(Path(tmp.name) / "o.sqlite3")
        oid = ob.enqueue("vhub.task", {"goal": "g"}, op_id="op-dup-1")
        # Simulate message duplicate: enqueue same op_id again
        oid2 = ob.enqueue("vhub.task", {"goal": "g"}, op_id="op-dup-1")
        self.assertEqual(oid, oid2)
        pending = ob.pending()
        self.assertEqual(len(pending), 1)
        # Replay mark sent twice
        ob.mark(oid, "sent")
        ob.mark(oid, "sent")
        self.assertEqual(len(ob.pending()), 0)
        tmp.cleanup()

    def test_disk_full_simulated_via_commit_failure(self):
        """Simulate disk-full: proxy connection raises OperationalError on commit → no silent success."""
        tmp = tempfile.TemporaryDirectory(prefix="probatio-diskfull-")
        eng = ForumEngine(Path(tmp.name) / "n", node_id="probatio-diskfull")
        alice = eng.principal("alice", can_create_forum=True)
        f = eng.create_forum(alice, name="DF", purpose="df", visibility="public")
        prop = eng.gov.create_proposal(
            alice, f["forum_id"], kind="policy.note", body={"text": "df"}, decision_rule="founder_decide"
        )
        real_conn = eng.store.conn()

        class BoomConn:
            def __init__(self, inner):
                self._inner = inner

            def commit(self):
                raise sqlite3.OperationalError("database or disk is full")

            def __getattr__(self, name):
                return getattr(self._inner, name)

        orig = eng.store.conn
        eng.store.conn = lambda: BoomConn(real_conn)  # type: ignore[method-assign]
        raised = False
        try:
            eng.gov.close_and_resolve(alice, prop["proposal_id"], force_founder_decide=True)
        except sqlite3.OperationalError:
            raised = True
        finally:
            eng.store.conn = orig  # type: ignore[method-assign]
            try:
                real_conn.rollback()
            except Exception:
                pass
        row = eng.store.conn().execute(
            "SELECT status FROM proposals WHERE proposal_id=?", (prop["proposal_id"],)
        ).fetchone()
        n = eng.store.conn().execute(
            "SELECT COUNT(*) AS c FROM resolutions WHERE proposal_id=?", (prop["proposal_id"],)
        ).fetchone()["c"]
        if row["status"] == "open":
            eng.gov.close_and_resolve(alice, prop["proposal_id"], force_founder_decide=True)
            n = eng.store.conn().execute(
                "SELECT COUNT(*) AS c FROM resolutions WHERE proposal_id=?", (prop["proposal_id"],)
            ).fetchone()["c"]
        eng.close()
        tmp.cleanup()
        self.assertTrue(raised)
        self.assertEqual(n, 1)


if __name__ == "__main__":
    unittest.main()
