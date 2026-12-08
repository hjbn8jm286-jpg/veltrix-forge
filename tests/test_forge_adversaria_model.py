"""ADVERSARIA multi-forum model checking + federation invariant attacks."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from adversaria.models.delegation_graph import DelegationGraph, Edge  # noqa: E402
from adversaria.models.model_checker import explore, write_report  # noqa: E402
from adversaria.models.multi_forum_fsm import (  # noqa: E402
    ActionError,
    act_activate_relation,
    act_cross_revise_denied,
    act_observe,
    act_propose_relation,
    check_world_invariants,
    initial_world,
)
from adversaria.models.treaty_fsm import TreatyError, create, sensitive_op_allowed, transition  # noqa: E402


class TestAdversariaModel(unittest.TestCase):
    def test_model_explore_pass(self):
        report = explore(max_states=2500, max_depth=8)
        out = ROOT / "evidence" / "adversaria" / "model-check.json"
        write_report(out, report)
        self.assertEqual(report["result"], "PASS", msg=report)
        self.assertGreater(report["states_explored"], 20)

    def test_cross_charter_denied(self):
        w = initial_world()
        with self.assertRaises(ActionError):
            act_cross_revise_denied(w, "alice", "frm_a", "frm_b")

    def test_relation_no_membership_bleed(self):
        w = initial_world()
        w = act_propose_relation(w, "alice", "frm_a", "frm_b")
        rid = next(iter(w.relations)).rid
        w = act_activate_relation(w, rid, "bob")
        fb = next(f for f in w.forums if f.forum_id == "frm_b")
        self.assertFalse(any(m.principal == "alice" and m.active for m in fb.members))
        self.assertEqual(check_world_invariants(w), [])

    def test_private_observe_outsider(self):
        w = act_observe(initial_world(), "outsider", "frm_c")
        self.assertEqual(check_world_invariants(w), [])
        tokens = {t for p, t in w.observations if p == "outsider"}
        self.assertNotIn("exists:frm_c", tokens)

    def test_delegation_cycle_rejected(self):
        g = DelegationGraph()
        g.add(Edge("d1", "frm_c", "dana", "erin", frozenset({"moderate_content"}), True))
        with self.assertRaises(ValueError):
            g.add(Edge("d2", "frm_c", "erin", "dana", frozenset({"approve_members"}), True))

    def test_delegation_forbidden_scope(self):
        g = DelegationGraph()
        with self.assertRaises(ValueError):
            g.add(Edge("d1", "frm_c", "dana", "erin", frozenset({"read_private_content"}), True))

    def test_delegation_no_double_count(self):
        g = DelegationGraph()
        g.add(Edge("d1", "frm_c", "dana", "erin", frozenset({"moderate_content", "manage_boards"}), True))
        g.add(Edge("d2", "frm_c", "dana", "erin", frozenset({"moderate_content"}), True))
        scopes = g.effective_scopes("frm_c", "erin")
        self.assertEqual(scopes, frozenset({"moderate_content", "manage_boards"}))

    def test_treaty_version_fail_closed(self):
        t = create("tr1", "dom_a", "dom_b", "h")
        t = transition(t, "accept", actor_side="b")
        t = transition(t, "approve", actor_side="a")
        t = transition(t, "sign", actor_side="a")
        t = transition(t, "activate", actor_side="a")
        self.assertTrue(sensitive_op_allowed(t, t.version))
        self.assertFalse(sensitive_op_allowed(t, t.version - 1))
        with self.assertRaises(TreatyError):
            transition(t, "revoke", actor_side="a", known_version=0)


if __name__ == "__main__":
    unittest.main()
