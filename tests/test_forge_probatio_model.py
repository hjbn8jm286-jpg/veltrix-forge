"""PROBATIO model checking + FSM↔implementation mapping tests."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from forge.engine import ForumEngine  # noqa: E402
from forge.errors import Forbidden  # noqa: E402
from probatio.models.governance_fsm import (  # noqa: E402
    ActionError,
    act_close,
    act_execute,
    act_propose,
    act_tamper_body,
    act_vote,
    check_invariants,
    initial_state,
)
from probatio.models.model_checker import explore, write_report  # noqa: E402


class TestProbatioModel(unittest.TestCase):
    def test_model_explore_pass(self):
        report = explore(max_states=3000, max_depth=10)
        out = ROOT / "evidence" / "probatio" / "model-check.json"
        write_report(out, report)
        self.assertEqual(report["result"], "PASS", msg=report.get("search_counterexamples"))
        self.assertEqual(report["attack_unexpected_accepts"], [])
        self.assertGreater(report["states_explored"], 50)

    def test_model_counterexample_maps_to_forge(self):
        """G4 tamper: model denies execute; FORGE must deny similarly."""
        s = initial_state()
        s = act_propose(s, "alice", "p1", "policy.note", "honest")
        s = act_close(s, "alice", "p1", founder_approve=True)
        s = act_tamper_body(s, "p1", "evil")
        with self.assertRaises(ActionError):
            act_execute(s, "alice", "res_p1")

        tmp = tempfile.TemporaryDirectory()
        eng = ForumEngine(Path(tmp.name) / "n", node_id="probatio-map")
        try:
            alice = eng.principal("alice", can_create_forum=True)
            f = eng.create_forum(alice, name="M", purpose="m", visibility="public")
            prop = eng.gov.create_proposal(
                alice, f["forum_id"], kind="policy.note", body={"text": "honest"}, decision_rule="founder_decide"
            )
            res = eng.gov.close_and_resolve(alice, prop["proposal_id"], force_founder_decide=True)
            eng.store.conn().execute(
                "UPDATE proposals SET body=? WHERE proposal_id=?",
                (json.dumps({"text": "evil"}), prop["proposal_id"]),
            )
            eng.store.conn().commit()
            with self.assertRaises(Forbidden):
                eng.gov.execute_resolution(alice, res["resolution_id"])
        finally:
            eng.close()
            tmp.cleanup()

    def test_initial_invariants_hold(self):
        self.assertEqual(check_invariants(initial_state()), [])

    def test_dup_vote_model(self):
        s = act_propose(initial_state(), "alice", "p", "policy.note", "b")
        s = act_vote(s, "alice", "p", "aye")
        with self.assertRaises(ActionError):
            act_vote(s, "alice", "p", "nay")


if __name__ == "__main__":
    unittest.main()
