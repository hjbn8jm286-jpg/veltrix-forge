"""ADVERSARIA network anomaly + distributed resolution + revocation under partition."""
from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from adversaria.distributed_resolution import DistributedResolutionStore  # noqa: E402
from adversaria.models.multi_forum_fsm import (  # noqa: E402
    ActionError,
    act_activate_relation,
    act_execute_decision,
    act_heal_partition,
    act_partition,
    act_propose_relation,
    act_revoke_member,
    act_decision,
    initial_world,
)
from adversaria.models.network_model import Network, classify_op  # noqa: E402


class TestAdversariaNetwork(unittest.TestCase):
    def test_partition_fail_closed_relation(self):
        w = act_partition(initial_world(), {"frm_a"})
        with self.assertRaises(ActionError):
            act_propose_relation(w, "alice", "frm_a", "frm_b")

    def test_partition_blocks_remote_auth_execute(self):
        w = initial_world()
        w = act_decision(w, "frm_a", "alice", "d1", "op1", "policy.note", "remote:treaty:1")
        w = act_partition(w, {"frm_a"})
        with self.assertRaises(ActionError):
            act_execute_decision(w, "d1", "alice")
        w = act_heal_partition(w)
        w = act_execute_decision(w, "d1", "alice")
        d = next(x for x in w.decisions if x.decision_id == "d1")
        self.assertEqual(d.status, "executed")

    def test_network_dup_and_drop(self):
        net = Network()
        net.send("m1", {"kind": "vote_local", "requires_remote": False}, dup=2)
        net.send("m2", {"kind": "federated_decision", "requires_remote": True}, drop=True)
        net.partition_on()
        net.send("m3", {"kind": "activate_treaty", "requires_remote": True})
        a = net.recv()
        b = net.recv()
        self.assertIsNotNone(a)
        self.assertIsNotNone(b)
        self.assertIsNone(net.recv())
        self.assertGreaterEqual(len(net.dropped), 2)
        self.assertEqual(classify_op("vote_local"), "local")
        self.assertEqual(classify_op("activate_treaty"), "needs_remote")

    def test_network_delay_reorder(self):
        net = Network()
        net.send("late", {"n": 1}, delay=2)
        net.send("early", {"n": 2}, delay=0)
        first = net.recv()
        self.assertEqual(first.payload["n"], 2)
        net.advance(2)
        second = net.recv()
        self.assertEqual(second.payload["n"], 1)

    def test_distributed_resolution_idempotent(self):
        with tempfile.TemporaryDirectory() as td:
            store = DistributedResolutionStore(Path(td) / "dr.sqlite3")
            d = store.begin_decision("frm_a", "live:alice", op_id="fixed-op")
            store.execute(d["decision_id"], {"board": "x"})
            with self.assertRaises(PermissionError):
                store.execute(d["decision_id"], {"board": "x"})
            with self.assertRaises(PermissionError):
                store.begin_decision("frm_a", "live:alice", op_id="fixed-op")
            with self.assertRaises(PermissionError):
                store.begin_decision("frm_a", "stale:old")
            oid = store.enqueue_external("vhub.task", {"g": 1}, op_id="ext-1")
            oid2 = store.enqueue_external("vhub.task", {"g": 1}, op_id="ext-1")
            self.assertEqual(oid, oid2)
            rec = store.reconcile()
            self.assertEqual(rec["executed"], 1)

    def test_revoke_then_execute_model(self):
        w = initial_world()
        w = act_decision(w, "frm_a", "alice", "d9", "op9", "policy.note", "live:alice")
        w = act_revoke_member(w, "frm_a", "alice")
        with self.assertRaises(ActionError):
            act_execute_decision(w, "d9", "alice")


if __name__ == "__main__":
    unittest.main()
