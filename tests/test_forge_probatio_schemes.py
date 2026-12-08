"""PROBATIO three-scheme experiments + outbox idempotency."""
from __future__ import annotations

import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from probatio.outbox import Outbox  # noqa: E402
from probatio.schemes.bench import run_bench  # noqa: E402
from probatio.schemes.scheme_b_events import SchemeB  # noqa: E402


class TestProbatioSchemes(unittest.TestCase):
    def test_bench_three_schemes(self):
        # Keep n modest: Scheme C seals Prisma containers
        results = run_bench(n=8)
        out = ROOT / "evidence" / "probatio" / "architecture-bench.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(results, indent=2) + "\n")
        self.assertIn("A_sqlite_ipc_facade", results)
        self.assertIn("B_event_sourced", results)
        self.assertIn("C_prisma_index", results)
        for name, row in results.items():
            self.assertEqual(row["conflict_denies"], 2, msg=name)
            self.assertGreater(row["size_bytes"], 0)
        self.assertTrue(results["B_event_sourced"]["rebuild_ok"])

    def test_event_chain_detects_tamper(self):
        with tempfile.TemporaryDirectory() as td:
            s = SchemeB(Path(td) / "b.sqlite3")
            bh = hashlib.sha256(b"x").hexdigest()
            s.propose("p0", bh)
            s.close("p0")
            # tamper log payload
            s.conn.execute("UPDATE log SET payload=? WHERE seq=1", ('{"pid":"p0","body_hash":"dead"}',))
            s.conn.commit()
            with self.assertRaises(RuntimeError):
                s.rebuild_projection()
            s.close_db()

    def test_outbox_idempotent_enqueue(self):
        with tempfile.TemporaryDirectory() as td:
            ob = Outbox(Path(td) / "outbox.sqlite3")
            oid = ob.enqueue("vhub.task", {"goal": "x"}, op_id="fixed-op-1")
            oid2 = ob.enqueue("vhub.task", {"goal": "x"}, op_id="fixed-op-1")
            self.assertEqual(oid, oid2)
            self.assertEqual(len(ob.pending()), 1)
            ob.mark(oid, "sent")
            self.assertEqual(len(ob.pending()), 0)


if __name__ == "__main__":
    unittest.main()
