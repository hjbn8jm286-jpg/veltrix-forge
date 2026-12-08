"""FORGE Phase1 — Chapter 30 host E2E (15 gates). Isolation test data only."""
from __future__ import annotations

import hashlib
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from forge.engine import ForumEngine  # noqa: E402
from forge.errors import Forbidden  # noqa: E402


class TestForgeGenesisE2E(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="forge-genesis-")
        self.base = Path(self.tmp.name)
        self.engine = ForumEngine(self.base / "node", node_id="forge-test-node")
        self.alice = self.engine.principal("alice", can_create_forum=True)
        self.bob = self.engine.principal("bob", can_create_forum=False)
        self.cara = self.engine.principal("cara", can_create_forum=False)
        self.gates: dict[str, bool] = {}

    def tearDown(self):
        self.engine.close()
        self.tmp.cleanup()

    def test_chapter30_two_forums_fifteen_gates(self):
        eng = self.engine

        # 1. Create two forums: A public, B private
        forum_a = eng.create_forum(
            self.alice,
            name="Agora Public",
            purpose="Open research discussion",
            visibility="public",
            governance_mode="founder",
            admission="approval",
            forum_kind="research",
        )
        forum_b = eng.create_forum(
            self.alice,
            name="Vault Private",
            purpose="Private study circle",
            visibility="private",
            governance_mode="founder",
            admission="approval",
            forum_kind="private_relation",
        )
        self.assertNotEqual(forum_a["forum_id"], forum_b["forum_id"])
        self.assertNotEqual(forum_a["domain_id"], forum_b["domain_id"])
        self.assertNotEqual(forum_a["forum_id"], forum_a["domain_id"])
        self.gates["1_create_two"] = True

        # 2. Independent governance rules / charters
        ca = eng.publish_charter(
            self.alice,
            forum_a["forum_id"],
            {"purpose": "Public agora rules v2", "membership": "approval", "content_rules": "civil"},
        )
        cb = eng.publish_charter(
            self.alice,
            forum_b["forum_id"],
            {"purpose": "Private vault rules v2", "membership": "approval", "content_rules": "sealed"},
        )
        self.assertEqual(ca["version"], 2)
        self.assertEqual(cb["version"], 2)
        self.gates["2_independent_rules"] = True

        # 3. Independent data + key ranges
        self.assertNotEqual(forum_a["content_key_hash"], forum_b["content_key_hash"])
        self.assertNotEqual(forum_a["content_key_once"], forum_b["content_key_once"])
        self.gates["3_independent_keys"] = True

        # 4. Membership join + approval (three identities: alice founder, bob/cara join A)
        req_b = eng.request_join(self.bob, forum_a["forum_id"])
        joined_b = eng.approve_join(self.alice, req_b["request_id"])
        self.assertEqual(joined_b["principal_id"], "bob")
        req_c = eng.request_join(self.cara, forum_a["forum_id"])
        joined_c = eng.approve_join(self.alice, req_c["request_id"])
        self.assertTrue(eng.verify_forum_credential(forum_a["forum_id"], joined_c["forum_credential_once"]["token"])["ok"])
        self.gates["4_membership"] = True

        # 5–7. Real topic / reply / edit history
        topic = eng.create_topic(
            self.alice, forum_a["forum_id"], board_id=forum_a["default_board_id"], title="What is autonomy?"
        )
        post1 = eng.create_post(self.alice, forum_a["forum_id"], topic_id=topic["topic_id"], body="Autonomy begins with domain boundaries.")
        reply = eng.create_post(
            self.bob,
            forum_a["forum_id"],
            topic_id=topic["topic_id"],
            body="And with membership that is not decrypt power.",
            parent_post_id=post1["post_id"],
        )
        edited = eng.edit_post(self.alice, forum_a["forum_id"], post1["post_id"], body="Autonomy begins with Forum≠Domain.")
        self.assertEqual(edited["revision"], 2)
        read = eng.read_post(self.bob, forum_a["forum_id"], post1["post_id"])
        self.assertIn("Forum≠Domain", read["body"])
        self.gates["5_topic"] = True
        self.gates["6_reply"] = True
        self.gates["7_edit_history"] = True

        # Private forum content for later gates
        b_board = eng.store.conn().execute(
            "SELECT board_id FROM boards WHERE forum_id=?", (forum_b["forum_id"],)
        ).fetchone()["board_id"]
        b_topic = eng.create_topic(self.alice, forum_b["forum_id"], board_id=b_board, title="Sealed note")
        b_post = eng.create_post(self.alice, forum_b["forum_id"], topic_id=b_topic["topic_id"], body="private-secret-payload")

        # 8. Private forum rejects unauthorized
        with self.assertRaises(Forbidden):
            eng.read_post(self.bob, forum_b["forum_id"], b_post["post_id"])
        cat = {f["forum_id"] for f in eng.public_catalog()}
        self.assertIn(forum_a["forum_id"], cat)
        self.assertNotIn(forum_b["forum_id"], cat)
        self.gates["8_private_rejects"] = True

        # 9. Parent/outsider cannot decrypt private forum via domain authority alone
        # bob is not member of B; alice cannot use try_decrypt to export key
        with self.assertRaises(Forbidden):
            eng.try_decrypt_as(self.bob, forum_b["forum_id"])
        with self.assertRaises(Forbidden):
            eng.try_decrypt_as(self.alice, forum_b["forum_id"])
        self.gates["9_no_default_decrypt"] = True

        # 10–11. Revoke member + old credential rejected
        old_tok = joined_b["forum_credential_once"]["token"]
        eng.revoke_member(self.alice, forum_a["forum_id"], "bob")
        with self.assertRaises(Forbidden):
            eng.verify_forum_credential(forum_a["forum_id"], old_tok)
        with self.assertRaises(Forbidden):
            eng.read_post(self.bob, forum_a["forum_id"], post1["post_id"])
        self.gates["10_revoke"] = True
        self.gates["11_old_cred_rejected"] = True

        # 12–14. Cold reopen restores; revoked stays dead
        data_dir = eng.data_dir
        eng.close()
        eng2 = ForumEngine(data_dir, node_id="forge-test-node")
        self.engine = eng2  # tearDown closes this
        restored = eng2.get_forum(forum_a["forum_id"])
        self.assertEqual(restored["status"], "ACTIVE")
        self.assertEqual(restored["name"], "Agora Public")
        # cara still member
        self.assertTrue(eng2._is_forum_member(forum_a["forum_id"], "cara"))
        with self.assertRaises(Forbidden):
            eng2.verify_forum_credential(forum_a["forum_id"], old_tok)
        # content still readable by active member
        body = eng2.read_post(self.cara, forum_a["forum_id"], post1["post_id"])["body"]
        self.assertIn("Forum≠Domain", body)
        self.gates["12_cold_reopen"] = True
        self.gates["13_restore_members"] = True
        self.gates["14_revoked_stays_dead"] = True

        # 15. Legal archive + authorized dissolve
        archived = eng2.archive_forum(self.alice, forum_a["forum_id"])
        self.assertEqual(archived["status"], "ARCHIVED")
        self.assertIn("bundle_sha256", archived["legal_export"])
        dissolved = eng2.dissolve_forum(self.alice, forum_b["forum_id"], confirm=True)
        self.assertEqual(dissolved["status"], "DISSOLVED")
        with self.assertRaises(Forbidden):
            eng2.read_post(self.alice, forum_b["forum_id"], b_post["post_id"])
        self.gates["15_archive_dissolve"] = True

        self.assertEqual(len(self.gates), 15)
        self.assertTrue(all(self.gates.values()))

        # Write evidence summary
        evidence = ROOT / "evidence" / "phase1-genesis-e2e.txt"
        evidence.parent.mkdir(parents=True, exist_ok=True)
        report = "\n".join(
            [
                "FORGE Phase1 Chapter30 E2E",
                f"forum_a={forum_a['forum_id']} domain_a={forum_a['domain_id']}",
                f"forum_b={forum_b['forum_id']} domain_b={forum_b['domain_id']}",
                f"gates_passed={sum(self.gates.values())}/15",
                *[f"{k}={v}" for k, v in sorted(self.gates.items())],
                "production_clearance=false",
                "live_market=0",
                "not_pluginforge=true",
                "foedus_cross_node=BLOCKED_not_claimed",
                "native_vos_client=NOT_IN_PHASE1",
            ]
        )
        evidence.write_text(report + "\n", encoding="utf-8")
        digest = hashlib.sha256(report.encode()).hexdigest()
        (ROOT / "evidence" / "phase1-genesis-e2e.sha256").write_text(digest + "\n", encoding="utf-8")


if __name__ == "__main__":
    unittest.main()
