"""ADVERSARIA model ↔ Host differential on shared op sequences."""
from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from adversaria.info_flow import run_info_flow_probe  # noqa: E402
from adversaria.models.multi_forum_fsm import (  # noqa: E402
    ActionError,
    act_cross_revise_denied,
    act_observe,
    initial_world,
)
from adversaria.schemes.competition import run_competition  # noqa: E402
from forge.engine import ForumEngine  # noqa: E402
from forge.errors import Forbidden  # noqa: E402


class TestAdversariaDifferential(unittest.TestCase):
    def test_cross_charter_model_and_host(self):
        # Model
        with self.assertRaises(ActionError):
            act_cross_revise_denied(initial_world(), "alice", "frm_a", "frm_b")
        # Host: two engines — A cannot mutate B charter via local APIs
        tmp = tempfile.TemporaryDirectory()
        ea = ForumEngine(Path(tmp.name) / "a", node_id="diff-a")
        eb = ForumEngine(Path(tmp.name) / "b", node_id="diff-b")
        try:
            alice = ea.principal("alice", can_create_forum=True)
            bob = eb.principal("bob", can_create_forum=True)
            fa = ea.create_forum(alice, name="A", purpose="a", visibility="public")
            fb = eb.create_forum(bob, name="B", purpose="b", visibility="public")
            before = eb.get_forum(fb["forum_id"])["charter_version"]
            # no API exists to revise peer charter — attempting create_proposal on peer id fails
            with self.assertRaises(Exception):
                ea.gov.create_proposal(
                    alice, fb["forum_id"], kind="revise_charter", body={"note": "x"}
                )
            after = eb.get_forum(fb["forum_id"])["charter_version"]
            self.assertEqual(before, after)
            self.assertNotEqual(fa["forum_id"], fb["forum_id"])
        finally:
            ea.close()
            eb.close()
            tmp.cleanup()

    def test_private_observe_model_and_host(self):
        w = act_observe(initial_world(), "outsider", "frm_c")
        tokens = {t for p, t in w.observations if p == "outsider"}
        self.assertNotIn("exists:frm_c", tokens)

        tmp = tempfile.TemporaryDirectory()
        eng = ForumEngine(Path(tmp.name) / "n", node_id="diff-if")
        try:
            hi = eng.principal("hi", can_create_forum=True)
            low = eng.principal("low", can_create_forum=False)
            pub = eng.create_forum(hi, name="Pub", purpose="p", visibility="public")
            priv = eng.create_forum(hi, name="Priv", purpose="s", visibility="private")
            ids = {i["forum_id"] for i in eng.foed.discover(low)["items"]}
            self.assertIn(pub["forum_id"], ids)
            self.assertNotIn(priv["forum_id"], ids)
        finally:
            eng.close()
            tmp.cleanup()

    def test_info_flow_probe(self):
        report = run_info_flow_probe(ROOT / "evidence" / "adversaria")
        self.assertTrue(report["pass"], msg=report)
        self.assertFalse(report["absolute_nonleak_claim"])

    def test_scheme_competition(self):
        results = run_competition(n=8)
        out = ROOT / "evidence" / "adversaria" / "architecture-competition.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        import json

        out.write_text(json.dumps(results, indent=2) + "\n")
        for name, row in results.items():
            self.assertEqual(row["replay_denies"], 1, msg=name)
            self.assertEqual(row["conflict_denies"], 1, msg=name)

    def test_g6_aligned(self):
        tmp = tempfile.TemporaryDirectory()
        eng = ForumEngine(Path(tmp.name) / "n", node_id="diff-g6")
        try:
            alice = eng.principal("alice", can_create_forum=True)
            f = eng.create_forum(alice, name="G", purpose="g", visibility="public")
            with self.assertRaises(Forbidden):
                eng.gov.create_proposal(alice, f["forum_id"], kind="revive_revoked", body={})
        finally:
            eng.close()
            tmp.cleanup()


if __name__ == "__main__":
    unittest.main()
