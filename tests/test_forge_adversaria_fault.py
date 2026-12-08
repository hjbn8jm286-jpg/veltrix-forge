"""ADVERSARIA fault injection — isolated dirs only."""
from __future__ import annotations

import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from forge.engine import ForumEngine  # noqa: E402
from forge.errors import Forbidden  # noqa: E402


_CRASH = r"""
import sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
from forge.engine import ForumEngine
db, node, pid, marker = sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5]
eng = ForumEngine(db, node_id=node)
alice = eng.principal("alice", can_create_forum=True)
r = eng.gov.close_and_resolve(alice, pid, force_founder_decide=True)
Path(marker).write_text(r["resolution_id"])
import os
os._exit(1)
"""


class TestAdversariaFault(unittest.TestCase):
    def test_crash_after_close(self):
        tmp = tempfile.TemporaryDirectory(prefix="adv-fault-")
        db = str(Path(tmp.name) / "n")
        eng = ForumEngine(db, node_id="adv-fault")
        alice = eng.principal("alice", can_create_forum=True)
        f = eng.create_forum(alice, name="F", purpose="f", visibility="public")
        prop = eng.gov.create_proposal(
            alice, f["forum_id"], kind="policy.note", body={"t": 1}, decision_rule="founder_decide"
        )
        pid = prop["proposal_id"]
        eng.close()
        marker = Path(tmp.name) / "rid.txt"
        p = subprocess.Popen([sys.executable, "-c", _CRASH, str(ROOT), db, "adv-fault", pid, str(marker)])
        p.wait(timeout=60)
        self.assertNotEqual(p.returncode, 0)
        eng2 = ForumEngine(db, node_id="adv-fault")
        n = eng2.store.conn().execute(
            "SELECT COUNT(*) AS c FROM resolutions WHERE proposal_id=?", (pid,)
        ).fetchone()["c"]
        alice2 = eng2.principal("alice", can_create_forum=True)
        with self.assertRaises(Forbidden):
            eng2.gov.close_and_resolve(alice2, pid, force_founder_decide=True)
        eng2.close()
        tmp.cleanup()
        self.assertEqual(n, 1)

    def test_partial_commit_proxy_then_recover(self):
        tmp = tempfile.TemporaryDirectory(prefix="adv-partial-")
        eng = ForumEngine(Path(tmp.name) / "n", node_id="adv-partial")
        alice = eng.principal("alice", can_create_forum=True)
        f = eng.create_forum(alice, name="P", purpose="p", visibility="public")
        prop = eng.gov.create_proposal(
            alice, f["forum_id"], kind="policy.note", body={"t": 1}, decision_rule="founder_decide"
        )
        real = eng.store.conn()

        class Boom:
            def __init__(self, inner):
                self._inner = inner

            def commit(self):
                raise sqlite3.OperationalError("disk full")

            def __getattr__(self, n):
                return getattr(self._inner, n)

        orig = eng.store.conn
        eng.store.conn = lambda: Boom(real)  # type: ignore
        raised = False
        try:
            eng.gov.close_and_resolve(alice, prop["proposal_id"], force_founder_decide=True)
        except sqlite3.OperationalError:
            raised = True
        finally:
            eng.store.conn = orig  # type: ignore
            try:
                real.rollback()
            except Exception:
                pass
        self.assertTrue(raised)
        row = eng.store.conn().execute(
            "SELECT status FROM proposals WHERE proposal_id=?", (prop["proposal_id"],)
        ).fetchone()
        if row["status"] == "open":
            eng.gov.close_and_resolve(alice, prop["proposal_id"], force_founder_decide=True)
        n = eng.store.conn().execute(
            "SELECT COUNT(*) AS c FROM resolutions WHERE proposal_id=?", (prop["proposal_id"],)
        ).fetchone()["c"]
        eng.close()
        tmp.cleanup()
        self.assertEqual(n, 1)

    def test_no_db_reset_on_failure(self):
        tmp = tempfile.TemporaryDirectory(prefix="adv-keep-")
        eng = ForumEngine(Path(tmp.name) / "n", node_id="adv-keep")
        alice = eng.principal("alice", can_create_forum=True)
        f = eng.create_forum(alice, name="K", purpose="k", visibility="public")
        fid = f["forum_id"]
        with self.assertRaises(Forbidden):
            eng.gov.create_proposal(alice, fid, kind="grant_decrypt", body={})
        # forum still exists — no wipe
        self.assertEqual(eng.get_forum(fid)["forum_id"], fid)
        eng.close()
        tmp.cleanup()


if __name__ == "__main__":
    unittest.main()
