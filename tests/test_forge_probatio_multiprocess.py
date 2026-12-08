"""PROBATIO multiprocess concurrency — separate processes & DB connections."""
from __future__ import annotations

import multiprocessing as mp
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def _worker_close(db: str, node: str, proposal_id: str, q: mp.Queue):
    from forge.engine import ForumEngine
    from forge.errors import Forbidden

    eng = ForumEngine(db, node_id=node)
    try:
        alice = eng.principal("alice", can_create_forum=True)
        try:
            r = eng.gov.close_and_resolve(alice, proposal_id, force_founder_decide=True)
            q.put(("ok", r["resolution_id"]))
        except Forbidden as e:
            q.put(("forbidden", str(e)))
        except Exception as e:
            q.put(("err", type(e).__name__ + ":" + str(e)))
    finally:
        eng.close()


def _worker_execute(db: str, node: str, resolution_id: str, q: mp.Queue):
    from forge.engine import ForumEngine
    from forge.errors import Forbidden

    eng = ForumEngine(db, node_id=node)
    try:
        alice = eng.principal("alice", can_create_forum=True)
        try:
            eng.gov.execute_resolution(alice, resolution_id)
            q.put(("ok", resolution_id))
        except Forbidden as e:
            q.put(("forbidden", str(e)))
        except Exception as e:
            q.put(("err", type(e).__name__ + ":" + str(e)))
    finally:
        eng.close()


class TestProbatioMultiprocess(unittest.TestCase):
    def test_multiprocess_close_single_resolution(self):
        from forge.engine import ForumEngine

        tmp = tempfile.TemporaryDirectory(prefix="probatio-mp-")
        db = str(Path(tmp.name) / "node")
        node = "probatio-mp"
        eng = ForumEngine(db, node_id=node)
        alice = eng.principal("alice", can_create_forum=True)
        f = eng.create_forum(alice, name="MP", purpose="mp", visibility="public")
        prop = eng.gov.create_proposal(
            alice, f["forum_id"], kind="policy.note", body={"text": "race"}, decision_rule="founder_decide"
        )
        pid = prop["proposal_id"]
        eng.close()

        q: mp.Queue = mp.Queue()
        procs = [
            mp.Process(target=_worker_close, args=(db, node, pid, q)),
            mp.Process(target=_worker_close, args=(db, node, pid, q)),
        ]
        for p in procs:
            p.start()
        for p in procs:
            p.join(timeout=30)
        results = [q.get(timeout=5) for _ in range(2)]
        oks = [r for r in results if r[0] == "ok"]
        dens = [r for r in results if r[0] == "forbidden"]
        self.assertEqual(len(oks), 1, msg=str(results))
        self.assertGreaterEqual(len(dens), 1)

        eng2 = ForumEngine(db, node_id=node)
        n = eng2.store.conn().execute(
            "SELECT COUNT(*) AS c FROM resolutions WHERE proposal_id=?", (pid,)
        ).fetchone()["c"]
        eng2.close()
        tmp.cleanup()
        self.assertEqual(n, 1)

    def test_multiprocess_execute_single_effect(self):
        from forge.engine import ForumEngine

        tmp = tempfile.TemporaryDirectory(prefix="probatio-mpx-")
        db = str(Path(tmp.name) / "node")
        node = "probatio-mpx"
        eng = ForumEngine(db, node_id=node)
        alice = eng.principal("alice", can_create_forum=True)
        f = eng.create_forum(alice, name="MPX", purpose="mpx", visibility="public")
        prop = eng.gov.create_proposal(
            alice, f["forum_id"], kind="board_adjust", body={"name": "lab"}, decision_rule="founder_decide"
        )
        res = eng.gov.close_and_resolve(alice, prop["proposal_id"], force_founder_decide=True)
        rid = res["resolution_id"]
        eng.close()

        q: mp.Queue = mp.Queue()
        procs = [
            mp.Process(target=_worker_execute, args=(db, node, rid, q)),
            mp.Process(target=_worker_execute, args=(db, node, rid, q)),
        ]
        for p in procs:
            p.start()
        for p in procs:
            p.join(timeout=30)
        results = [q.get(timeout=5) for _ in range(2)]
        oks = [r for r in results if r[0] == "ok"]
        self.assertEqual(len(oks), 1, msg=str(results))

        eng2 = ForumEngine(db, node_id=node)
        st = eng2.gov.resolution_state(rid)
        boards = eng2.store.conn().execute(
            "SELECT COUNT(*) AS c FROM boards WHERE forum_id=? AND name='lab'", (f["forum_id"],)
        ).fetchone()["c"]
        eng2.close()
        tmp.cleanup()
        self.assertEqual(st["execution_status"], "executed")
        self.assertEqual(boards, 1)


if __name__ == "__main__":
    unittest.main()
