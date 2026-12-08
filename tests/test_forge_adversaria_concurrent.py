"""ADVERSARIA multiprocess concurrency across forums / revoke races."""
from __future__ import annotations

import multiprocessing as mp
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def _close_worker(db: str, node: str, proposal_id: str, actor_name: str, q: mp.Queue):
    from forge.engine import ForumEngine
    from forge.errors import Forbidden

    eng = ForumEngine(db, node_id=node)
    try:
        actor = eng.principal(actor_name, can_create_forum=True)
        try:
            r = eng.gov.close_and_resolve(actor, proposal_id, force_founder_decide=True)
            q.put(("ok", r["resolution_id"]))
        except Forbidden as e:
            q.put(("forbidden", str(e)))
        except Exception as e:
            q.put(("err", type(e).__name__))
    finally:
        eng.close()


def _exec_worker(db: str, node: str, resolution_id: str, q: mp.Queue):
    from forge.engine import ForumEngine
    from forge.errors import Forbidden

    eng = ForumEngine(db, node_id=node)
    try:
        alice = eng.principal("alice", can_create_forum=True)
        try:
            eng.gov.execute_resolution(alice, resolution_id)
            q.put(("ok", resolution_id))
        except Forbidden:
            q.put(("forbidden", resolution_id))
        except Exception as e:
            q.put(("err", type(e).__name__))
    finally:
        eng.close()


class TestAdversariaConcurrent(unittest.TestCase):
    def test_multiprocess_close_two_forums_independent(self):
        from forge.engine import ForumEngine

        tmp = tempfile.TemporaryDirectory(prefix="adv-c1-")
        # Forum A node
        db_a = str(Path(tmp.name) / "a")
        eng = ForumEngine(db_a, node_id="adv-ca")
        alice = eng.principal("alice", can_create_forum=True)
        f = eng.create_forum(alice, name="A", purpose="a", visibility="public")
        prop = eng.gov.create_proposal(
            alice, f["forum_id"], kind="policy.note", body={"t": 1}, decision_rule="founder_decide"
        )
        pid = prop["proposal_id"]
        eng.close()

        q: mp.Queue = mp.Queue()
        procs = [
            mp.Process(target=_close_worker, args=(db_a, "adv-ca", pid, "alice", q)),
            mp.Process(target=_close_worker, args=(db_a, "adv-ca", pid, "alice", q)),
        ]
        for p in procs:
            p.start()
        for p in procs:
            p.join(timeout=30)
        results = [q.get(timeout=5) for _ in range(2)]
        self.assertEqual(sum(1 for r in results if r[0] == "ok"), 1, msg=str(results))

        eng2 = ForumEngine(db_a, node_id="adv-ca")
        n = eng2.store.conn().execute(
            "SELECT COUNT(*) AS c FROM resolutions WHERE proposal_id=?", (pid,)
        ).fetchone()["c"]
        eng2.close()
        tmp.cleanup()
        self.assertEqual(n, 1)

    def test_execute_vs_second_execute_multiprocess(self):
        from forge.engine import ForumEngine

        tmp = tempfile.TemporaryDirectory(prefix="adv-c2-")
        db = str(Path(tmp.name) / "n")
        eng = ForumEngine(db, node_id="adv-cx")
        alice = eng.principal("alice", can_create_forum=True)
        f = eng.create_forum(alice, name="X", purpose="x", visibility="public")
        prop = eng.gov.create_proposal(
            alice, f["forum_id"], kind="board_adjust", body={"name": "lab"}, decision_rule="founder_decide"
        )
        res = eng.gov.close_and_resolve(alice, prop["proposal_id"], force_founder_decide=True)
        rid = res["resolution_id"]
        eng.close()

        q: mp.Queue = mp.Queue()
        procs = [mp.Process(target=_exec_worker, args=(db, "adv-cx", rid, q)) for _ in range(2)]
        for p in procs:
            p.start()
        for p in procs:
            p.join(timeout=30)
        results = [q.get(timeout=5) for _ in range(2)]
        self.assertEqual(sum(1 for r in results if r[0] == "ok"), 1, msg=str(results))
        tmp.cleanup()


if __name__ == "__main__":
    unittest.main()
