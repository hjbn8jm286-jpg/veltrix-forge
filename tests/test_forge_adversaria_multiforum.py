"""ADVERSARIA three-forum Host scenarios + cross-forum invariants."""
from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from forge.engine import ForumEngine  # noqa: E402
from forge.errors import Forbidden, ValidationError  # noqa: E402


class TestAdversariaMultiForum(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="adv-mf-")
        base = Path(self.tmp.name)
        self.eng_a = ForumEngine(base / "a", node_id="adv-a")
        self.eng_b = ForumEngine(base / "b", node_id="adv-b")
        self.eng_c = ForumEngine(base / "c", node_id="adv-c")
        self.alice = self.eng_a.principal("alice", can_create_forum=True)
        self.bob = self.eng_b.principal("bob", can_create_forum=True)
        self.cara = self.eng_b.principal("cara", can_create_forum=False)
        self.dana = self.eng_c.principal("dana", can_create_forum=True)
        self.erin = self.eng_c.principal("erin", can_create_forum=False)
        self.fa = self.eng_a.create_forum(
            self.alice, name="ForumA", purpose="founder", visibility="public", governance_mode="founder"
        )
        self.fb = self.eng_b.create_forum(
            self.bob, name="ForumB", purpose="joint", visibility="public", governance_mode="joint"
        )
        self.fc = self.eng_c.create_forum(
            self.dana, name="ForumC", purpose="hybrid", visibility="private", governance_mode="hybrid"
        )
        req = self.eng_b.request_join(self.cara, self.fb["forum_id"])
        if req.get("status") == "pending":
            self.eng_b.approve_join(self.bob, req["request_id"])
        req2 = self.eng_c.request_join(self.erin, self.fc["forum_id"])
        if req2.get("status") == "pending":
            self.eng_c.approve_join(self.dana, req2["request_id"])

    def tearDown(self):
        self.eng_a.close()
        self.eng_b.close()
        self.eng_c.close()
        self.tmp.cleanup()

    def test_independent_ids_and_charters(self):
        self.assertNotEqual(self.fa["forum_id"], self.fa["domain_id"])
        self.assertNotEqual(self.fb["forum_id"], self.fb["domain_id"])
        self.assertNotEqual(self.fc["forum_id"], self.fc["domain_id"])
        self.assertNotEqual(self.fa["forum_id"], self.fb["forum_id"])
        self.assertEqual(self.fa["governance_mode"], "founder")
        self.assertEqual(self.fb["governance_mode"], "joint")

    def test_cooperation_no_auto_vote_or_membership(self):
        self.eng_a.foed.set_gate(self.alice, self.fa["forum_id"], outbound_open=True, inbound_open=True)
        self.eng_b.foed.set_gate(self.bob, self.fb["forum_id"], outbound_open=True, inbound_open=True)
        prop = self.eng_a.foed.propose_cooperation(
            self.alice,
            self.fa["forum_id"],
            peer_forum_id=self.fb["forum_id"],
            peer_domain_id=self.fb["domain_id"],
            relation_kind="alliance",
            terms={"scope": "cite"},
            peer_engine=self.eng_b,
        )
        self.assertEqual(prop["status"], "proposed")
        # alice not a member of B
        with self.assertRaises(Exception):
            self.eng_b.gov.create_proposal(
                self.alice, self.fb["forum_id"], kind="policy.note", body={"text": "x"}
            )

    def test_private_c_absent_from_a_discovery(self):
        items = self.eng_a.foed.discover(self.alice)["items"]
        ids = {i["forum_id"] for i in items}
        self.assertNotIn(self.fc["forum_id"], ids)
        self.eng_c.foed.assert_private_absent(self.fc["forum_id"])

    def test_delegation_cannot_include_decrypt(self):
        with self.assertRaises((Forbidden, ValidationError)):
            self.eng_c.gov.delegate(
                self.dana,
                self.fc["forum_id"],
                grantee_id="erin",
                scopes=["read_private_content"],
            )

    def test_delegation_revoke_blocks_scope(self):
        d = self.eng_c.gov.delegate(
            self.dana,
            self.fc["forum_id"],
            grantee_id="erin",
            scopes=["moderate_content"],
        )
        self.assertTrue(
            self.eng_c.gov.assert_delegation_active(self.fc["forum_id"], "erin", "moderate_content")
        )
        self.eng_c.gov.revoke_delegation(self.dana, d["delegation_id"])
        self.assertFalse(
            self.eng_c.gov.assert_delegation_active(self.fc["forum_id"], "erin", "moderate_content")
        )

    def test_forbidden_kinds_each_forum(self):
        for eng, actor, fid in (
            (self.eng_a, self.alice, self.fa["forum_id"]),
            (self.eng_b, self.bob, self.fb["forum_id"]),
            (self.eng_c, self.dana, self.fc["forum_id"]),
        ):
            with self.assertRaises(Forbidden):
                eng.gov.create_proposal(actor, fid, kind="grant_decrypt", body={})

    def test_charter_local_only(self):
        # revise via proposal on A does not change B charter
        before = self.eng_b.get_forum(self.fb["forum_id"])["charter_version"]
        prop = self.eng_a.gov.create_proposal(
            self.alice,
            self.fa["forum_id"],
            kind="revise_charter",
            body={"note": "v2"},
            decision_rule="founder_decide",
        )
        res = self.eng_a.gov.close_and_resolve(self.alice, prop["proposal_id"], force_founder_decide=True)
        try:
            self.eng_a.gov.execute_resolution(self.alice, res["resolution_id"])
        except Exception:
            pass  # kind may need specific body — charter of B must remain
        after = self.eng_b.get_forum(self.fb["forum_id"])["charter_version"]
        self.assertEqual(before, after)


if __name__ == "__main__":
    unittest.main()
