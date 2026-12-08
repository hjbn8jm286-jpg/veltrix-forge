"""FORGE Phase2 CONSTITUTIO — Chapter 23 real governance E2E (22 gates).

Isolation data only. No forged members/votes/resolutions.
"""
from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from forge.engine import ForumEngine  # noqa: E402
from forge.errors import Forbidden  # noqa: E402


class TestForgeConstitutioE2E(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="forge-constitutio-")
        self.base = Path(self.tmp.name)
        self.engine = ForumEngine(self.base / "node", node_id="forge-constitutio-node")
        self.alice = self.engine.principal("alice", can_create_forum=True)
        self.bob = self.engine.principal("bob", can_create_forum=True)
        self.cara = self.engine.principal("cara", can_create_forum=False)
        self.dana = self.engine.principal("dana", can_create_forum=False)
        self.gates: dict[str, bool] = {}

    def tearDown(self):
        self.engine.close()
        self.tmp.cleanup()

    def _join(self, eng, founder, member, forum_id: str):
        req = eng.request_join(member, forum_id)
        if req.get("status") == "pending":
            return eng.approve_join(founder, req["request_id"])
        return req

    def test_chapter23_twenty_two_gates(self):
        eng = self.engine
        gov = eng.gov

        # 1. Founder-governed forum
        founder_forum = eng.create_forum(
            self.alice,
            name="Founder Agora",
            purpose="Founder-led community",
            visibility="public",
            governance_mode="founder",
            admission="approval",
        )
        self.assertEqual(founder_forum["governance_mode"], "founder")
        self.assertNotEqual(founder_forum["forum_id"], founder_forum["domain_id"])
        self.gates["1_founder_forum"] = True

        # 2. Joint-governed forum
        joint_forum = eng.create_forum(
            self.bob,
            name="Joint Senate",
            purpose="Member co-governance",
            visibility="restricted",
            governance_mode="joint",
            admission="approval",
        )
        self.assertEqual(joint_forum["governance_mode"], "joint")
        self.assertNotEqual(joint_forum["forum_id"], founder_forum["forum_id"])
        self.assertNotEqual(joint_forum["domain_id"], founder_forum["domain_id"])
        self.gates["2_joint_forum"] = True

        # 3. Independent constitutions
        ch_f = eng.get_charter(founder_forum["forum_id"])
        ch_j = eng.get_charter(joint_forum["forum_id"])
        self.assertEqual(ch_f["governance_mode"], "founder")
        self.assertEqual(ch_j["governance_mode"], "joint")
        self.assertIn("voting_rules", ch_f)
        self.assertIn("crypto_invariants", ch_j)
        self.assertEqual(ch_f["forum_id"], founder_forum["forum_id"])
        self.assertEqual(ch_j["domain_id"], joint_forum["domain_id"])
        self.gates["3_independent_charters"] = True

        # Populate joint forum: bob founder + alice/cara/dana members (4 voting identities)
        self._join(eng, self.bob, self.alice, joint_forum["forum_id"])
        self._join(eng, self.bob, self.cara, joint_forum["forum_id"])
        self._join(eng, self.bob, self.dana, joint_forum["forum_id"])
        self._join(eng, self.alice, self.cara, founder_forum["forum_id"])

        # 4. Mode permission differences
        # Founder forum: cara (member) cannot propose revise_charter
        with self.assertRaises(Forbidden):
            gov.create_proposal(
                self.cara,
                founder_forum["forum_id"],
                kind="revise_charter",
                body={"charter": {"purpose": "hijack"}},
            )
        # Joint forum: cara (member/voter) CAN propose
        prop_ok = gov.create_proposal(
            self.cara,
            joint_forum["forum_id"],
            kind="policy.note",
            body={"text": "civil discourse"},
            deadline_hours=48,
        )
        self.assertEqual(prop_ok["status"], "open")
        self.gates["4_mode_permission_diff"] = True

        # 5. Legal governance proposal (joint board_adjust)
        prop = gov.create_proposal(
            self.bob,
            joint_forum["forum_id"],
            kind="board_adjust",
            body={"name": "governance"},
            deadline_hours=48,
        )
        self.assertTrue(prop["proposal_id"].startswith("prop_"))
        self.assertEqual(prop["decision_rule"], "member_majority")
        self.assertEqual(len(prop["voter_snapshot"]), 4)
        self.gates["5_legal_proposal"] = True

        # 6. Unauthorized proposal rejected
        outsider = eng.principal("eve", can_create_forum=False)
        with self.assertRaises(Forbidden):
            gov.create_proposal(
                outsider,
                joint_forum["forum_id"],
                kind="policy.note",
                body={"text": "intrusion"},
            )
        with self.assertRaises(Forbidden):
            gov.create_proposal(
                self.cara,
                joint_forum["forum_id"],
                kind="grant_decrypt",
                body={},
            )
        self.gates["6_unauthorized_proposal_denied"] = True

        # 7. Real member voting
        gov.cast_vote(self.bob, prop["proposal_id"], choice="aye")
        gov.cast_vote(self.alice, prop["proposal_id"], choice="aye")
        gov.cast_vote(self.cara, prop["proposal_id"], choice="aye")
        tally = gov.tally(prop["proposal_id"])
        self.assertEqual(tally["aye"], 3)
        self.gates["7_real_votes"] = True

        # 8. Duplicate vote rejected
        with self.assertRaises(Forbidden):
            gov.cast_vote(self.bob, prop["proposal_id"], choice="nay")
        self.gates["8_duplicate_vote_denied"] = True

        # 9. Quorum shortfall
        short_prop = gov.create_proposal(
            self.bob,
            joint_forum["forum_id"],
            kind="policy.note",
            body={"text": "needs quorum"},
        )
        # Only 1 of 4 votes → quorum 50% needs 2
        gov.cast_vote(self.bob, short_prop["proposal_id"], choice="aye")
        short_tally = gov.tally(short_prop["proposal_id"])
        self.assertFalse(short_tally["quorum_met"])
        short_res = gov.close_and_resolve(self.bob, short_prop["proposal_id"])
        self.assertEqual(short_res["status"], "rejected")
        self.gates["9_quorum_shortfall"] = True

        # 10. Legal proposal passes
        # dana abstains — still 3 aye / 4 cast meets quorum; ratio ok
        gov.cast_vote(self.dana, prop["proposal_id"], choice="abstain")
        passed = gov.close_and_resolve(self.bob, prop["proposal_id"])
        self.assertEqual(passed["status"], "passed")
        self.assertTrue(passed["tally"]["passed"])
        self.gates["10_proposal_passes"] = True

        # 11. Failed proposal cannot execute
        with self.assertRaises(Forbidden):
            gov.execute_resolution(self.bob, short_res["resolution_id"])
        self.gates["11_failed_not_executed"] = True

        # 12. Real resolution execution
        exec1 = gov.execute_resolution(self.bob, passed["resolution_id"])
        self.assertEqual(exec1["execution_status"], "executed")
        self.assertEqual(exec1["evidence"]["applied"], "board_adjust")
        boards = eng.store.conn().execute(
            "SELECT name FROM boards WHERE forum_id=? AND name='governance'",
            (joint_forum["forum_id"],),
        ).fetchall()
        self.assertEqual(len(boards), 1)
        self.gates["12_resolution_executed"] = True

        # 13. Duplicate resolution execution rejected
        with self.assertRaises(Forbidden):
            gov.execute_resolution(self.bob, passed["resolution_id"])
        self.gates["13_duplicate_exec_denied"] = True

        # 14. Legal delegation
        dlg = gov.delegate(
            self.bob,
            joint_forum["forum_id"],
            grantee_id="dana",
            scopes=["moderate_content", "approve_members"],
            expires_hours=24,
        )
        self.assertEqual(dlg["scopes"], ["moderate_content", "approve_members"])
        self.assertTrue(gov.assert_delegation_active(joint_forum["forum_id"], "dana", "moderate_content"))
        mod = gov.moderate(
            self.dana,
            joint_forum["forum_id"],
            target_type="post",
            target_id="post_dummy",
            action="hide",
            reason="spam",
        )
        self.assertEqual(mod["status"], "active")
        self.gates["14_delegation_ok"] = True

        # 15. Revoke delegation → inactive
        gov.revoke_delegation(self.bob, dlg["delegation_id"])
        self.assertFalse(gov.assert_delegation_active(joint_forum["forum_id"], "dana", "moderate_content"))
        with self.assertRaises(Forbidden):
            gov.moderate(
                self.dana,
                joint_forum["forum_id"],
                target_type="post",
                target_id="post_dummy2",
                action="hide",
            )
        self.gates["15_delegation_revoked"] = True

        # 16. Legal charter revision via vote
        rev_prop = gov.create_proposal(
            self.bob,
            joint_forum["forum_id"],
            kind="revise_charter",
            body={
                "charter": {
                    **eng.get_charter(joint_forum["forum_id"]),
                    "purpose": "Member co-governance v2",
                    "amendment_note": "phase2 constitutio",
                }
            },
        )
        for p in (self.bob, self.alice, self.cara, self.dana):
            gov.cast_vote(p, rev_prop["proposal_id"], choice="aye")
        rev_res = gov.close_and_resolve(self.bob, rev_prop["proposal_id"])
        self.assertEqual(rev_res["status"], "passed")
        rev_exec = gov.execute_resolution(self.bob, rev_res["resolution_id"])
        self.assertEqual(rev_exec["evidence"]["applied"], "revise_charter")
        self.assertGreaterEqual(rev_exec["evidence"]["version"], 2)
        ch_after = eng.get_charter(joint_forum["forum_id"])
        self.assertIn("Member co-governance v2", ch_after["purpose"])
        self.gates["16_charter_revision"] = True

        # 17. Governance mode transition (joint → hybrid) via legal vote
        mode_prop = gov.create_proposal(
            self.bob,
            joint_forum["forum_id"],
            kind="change_governance_mode",
            body={"governance_mode": "hybrid"},
        )
        self.assertEqual(mode_prop["decision_rule"], "member_majority")
        for p in (self.bob, self.alice, self.cara):
            gov.cast_vote(p, mode_prop["proposal_id"], choice="aye")
        mode_res = gov.close_and_resolve(self.bob, mode_prop["proposal_id"])
        self.assertEqual(mode_res["status"], "passed")
        mode_exec = gov.execute_resolution(self.bob, mode_res["resolution_id"])
        self.assertEqual(mode_exec["evidence"]["to"], "hybrid")
        self.assertEqual(eng.get_forum(joint_forum["forum_id"])["governance_mode"], "hybrid")
        self.gates["17_mode_transition"] = True

        # 18. Governor cannot decrypt unauthorized private content
        private = eng.create_forum(
            self.alice,
            name="Private Vault",
            purpose="Sealed notes",
            visibility="private",
            governance_mode="founder",
            admission="approval",
        )
        board = private["default_board_id"]
        topic = eng.create_topic(self.alice, private["forum_id"], board_id=board, title="secret")
        post = eng.create_post(
            self.alice, private["forum_id"], topic_id=topic["topic_id"], body="classified payload"
        )
        # bob is founder of joint forum, NOT member of private
        with self.assertRaises(Forbidden):
            eng.read_post(self.bob, private["forum_id"], post["post_id"])
        with self.assertRaises(Forbidden):
            eng.try_decrypt_as(self.bob, private["forum_id"])
        self.gates["18_no_decrypt_cross"] = True

        # 19. Cross-forum governance abuse rejected
        fprop = gov.create_proposal(
            self.alice,
            founder_forum["forum_id"],
            kind="policy.note",
            body={"text": "founder note"},
            decision_rule="founder_decide",
        )
        # dana is not in founder-forum voter snapshot
        with self.assertRaises(Forbidden):
            gov.cast_vote(self.dana, fprop["proposal_id"], choice="aye")
        # bob is not a member of founder forum
        with self.assertRaises(Forbidden):
            gov.create_proposal(
                self.bob,
                founder_forum["forum_id"],
                kind="revise_charter",
                body={"charter": {"purpose": "cross"}},
            )
        self.gates["19_cross_forum_denied"] = True

        # 20. Cold restart restores governance history + current auth
        data_dir = eng.data_dir
        node_id = eng.node_id
        joint_id = joint_forum["forum_id"]
        res_id = passed["resolution_id"]
        eng.close()
        eng2 = ForumEngine(data_dir, node_id=node_id)
        self.engine = eng2  # tearDown closes this
        restored = eng2.get_forum(joint_id)
        self.assertEqual(restored["governance_mode"], "hybrid")
        rstate = eng2.gov.resolution_state(res_id)
        self.assertEqual(rstate["execution_status"], "executed")
        ch = eng2.get_charter(joint_id)
        self.assertIn("v2", ch["purpose"])
        self.assertTrue(eng2._is_forum_member(joint_id, "bob", roles=("founder",)))
        self.gates["20_cold_restart"] = True

        # 21. Old revoked credential still rejected
        eng2.revoke_member(eng2.principal("bob", can_create_forum=True), joint_id, "cara")
        with self.assertRaises(Forbidden):
            eng2.gov.create_proposal(
                eng2.principal("cara"),
                joint_id,
                kind="policy.note",
                body={"text": "after revoke"},
            )
        with self.assertRaises(Forbidden):
            # cara cannot vote on new proposal
            np = eng2.gov.create_proposal(
                eng2.principal("bob", can_create_forum=True),
                joint_id,
                kind="policy.note",
                body={"text": "post-revoke vote test"},
            )
            eng2.gov.cast_vote(eng2.principal("cara"), np["proposal_id"], choice="aye")
        self.gates["21_revoked_still_denied"] = True

        # 22. Crash consistency: resolution status matches execution side-effects
        # Simulate partial-failure path: rejected resolution stays not_applicable;
        # executed resolution remains executed after reopen (already verified).
        # Force a failed execute attempt on already-executed → state unchanged.
        before = eng2.gov.resolution_state(res_id)
        with self.assertRaises(Forbidden):
            eng2.gov.execute_resolution(eng2.principal("bob", can_create_forum=True), res_id)
        after = eng2.gov.resolution_state(res_id)
        self.assertEqual(before["execution_status"], after["execution_status"])
        self.assertEqual(after["execution_status"], "executed")
        # Founder decide reject path leaves not_applicable
        f_close = eng2.gov.close_and_resolve(
            eng2.principal("alice", can_create_forum=True),
            fprop["proposal_id"],
            force_founder_decide=False,
        )
        self.assertEqual(f_close["status"], "rejected")
        self.assertEqual(
            eng2.gov.resolution_state(f_close["resolution_id"])["execution_status"],
            "not_applicable",
        )
        self.gates["22_crash_consistency"] = True

        self.assertEqual(len(self.gates), 22)
        for k, v in sorted(self.gates.items()):
            self.assertTrue(v, msg=k)


if __name__ == "__main__":
    unittest.main()
