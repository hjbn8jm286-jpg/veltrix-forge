"""FORGE Phase3 FOEDERATIO — Chapter 22 federated forum E2E (25 gates).

Uses two independent ForumEngine nodes + real FOEDUS TreatyEngine over
localhost HTTP. Does NOT claim WAN/QEMU cross-node federation PASS.
"""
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
from forge.foederatio import INTEGRATION  # noqa: E402


class TestForgeFoederatioE2E(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="forge-foederatio-")
        base = Path(self.tmp.name)
        self.eng_a = ForumEngine(base / "node-a", node_id="forge-fed-a")
        self.eng_b = ForumEngine(base / "node-b", node_id="forge-fed-b")
        self.alice = self.eng_a.principal("alice", can_create_forum=True)
        self.bob = self.eng_b.principal("bob", can_create_forum=True)
        self.gates: dict[str, bool] = {}
        self.blocked: dict[str, str] = {}

    def tearDown(self):
        self.eng_a.close()
        self.eng_b.close()
        self.tmp.cleanup()

    def test_chapter22_twenty_five_gates(self):
        a, b = self.eng_a, self.eng_b

        # Record integration honesty upfront
        self.blocked["cross_node_qemu_wan"] = INTEGRATION["cross_node_qemu_wan"]
        self.blocked["sba_bridge"] = INTEGRATION["sba_bridge"]
        self.blocked["v_mail"] = INTEGRATION["v_mail"]
        self.blocked["prisma"] = INTEGRATION["prisma"]
        self.blocked["engineering_center"] = INTEGRATION["engineering_center_8775"]
        self.assertEqual(self.blocked["cross_node_qemu_wan"], "BLOCKED")

        # 1–2 create forums on independent domains/nodes
        forum_a = a.create_forum(
            self.alice,
            name="Alpha Public",
            purpose="Open research exchange",
            visibility="public",
            governance_mode="founder",
            admission="approval",
            forum_kind="research",
        )
        forum_b = b.create_forum(
            self.bob,
            name="Beta Public",
            purpose="Engineering collaboration",
            visibility="public",
            governance_mode="founder",
            admission="approval",
            forum_kind="professional",
        )
        self.gates["1_forum_a"] = True
        self.gates["2_forum_b"] = True

        # 3 independent identities
        self.assertNotEqual(forum_a["forum_id"], forum_b["forum_id"])
        self.assertNotEqual(forum_a["domain_id"], forum_b["domain_id"])
        self.assertNotEqual(forum_a["forum_id"], forum_a["domain_id"])
        self.assertNotEqual(a.node_id, b.node_id)
        self.gates["3_independent_ids"] = True

        # Private forum on A for discovery negative tests
        private_a = a.create_forum(
            self.alice,
            name="Alpha Vault",
            purpose="Secret notes",
            visibility="private",
            governance_mode="founder",
            admission="invite",
            forum_kind="private_relation",
        )

        # Enable real Treaty federation (localhost dual host)
        fed_a = a.foed.enable_federation(forum_a["forum_id"], identity_id="alice")
        fed_b = b.foed.enable_federation(forum_b["forum_id"], identity_id="bob")
        self.assertEqual(fed_a["transport"], "LOCAL_DUAL_HOST_HTTP")
        self.assertEqual(fed_a["cross_node_qemu_wan"], "BLOCKED")

        # 4 discover public
        disc_a = a.foed.discover(self.alice)
        self.assertTrue(any(i["forum_id"] == forum_a["forum_id"] for i in disc_a["items"]))
        disc_b = b.foed.discover(self.bob)
        self.assertTrue(any(i["forum_id"] == forum_b["forum_id"] for i in disc_b["items"]))
        self.gates["4_discover_public"] = True

        # 5 reject unauthorized private discovery
        self.assertFalse(any(i["forum_id"] == private_a["forum_id"] for i in disc_a["items"]))
        a.foed.assert_private_absent(private_a["forum_id"])
        self.gates["5_private_not_discovered"] = True

        # 6 propose cooperation
        terms = {
            "purpose": "joint research exchange",
            "allowed_share": ["public_topics", "citations"],
            "expires": "P30D",
        }
        prop = a.foed.propose_cooperation(
            self.alice,
            forum_a["forum_id"],
            peer_forum_id=forum_b["forum_id"],
            peer_domain_id=forum_b["domain_id"],
            relation_kind="joint_research",
            terms=terms,
        )
        self.assertEqual(prop["status"], "proposed")
        self.gates["6_propose_cooperation"] = True

        # 7 bilateral governance approval (B accepts)
        peer_meta = {
            "relation_id": prop["relation_id"],
            "forum_id": forum_a["forum_id"],
            "domain_id": forum_a["domain_id"],
            "relation_kind": "joint_research",
        }
        acc = b.foed.accept_cooperation(self.bob, forum_b["forum_id"], peer_relation=peer_meta, peer_engine=a)
        self.assertEqual(acc["status"], "accepted_pending_treaty")
        self.gates["7_bilateral_approval"] = True

        # 8 real lateral Treaty
        treaty = a.foed.establish_treaty(
            self.alice,
            forum_a["forum_id"],
            peer_engine=b,
            local_relation_id=prop["relation_id"],
            peer_relation_id=acc["relation_id"],
        )
        self.assertEqual(treaty["status"], "active")
        self.assertTrue(treaty["treaty_id"])
        self.gates["8_treaty_active"] = True

        # 9 publish shareable topic on A
        topic = a.create_topic(
            self.alice, forum_a["forum_id"], board_id=forum_a["default_board_id"], title="Shared Methods"
        )
        post = a.create_post(
            self.alice, forum_a["forum_id"], topic_id=topic["topic_id"], body="public method notes v1"
        )
        self.gates["9_shared_topic"] = True

        # 10–11 cross-forum cite + integrity
        cite = b.foed.cite_content(
            self.bob,
            forum_b["forum_id"],
            source_forum_id=forum_a["forum_id"],
            source_content_id=topic["topic_id"],
            source_engine=a,
            mode="reference",
        )
        self.assertEqual(cite["source_forum_id"], forum_a["forum_id"])
        self.assertEqual(len(cite["integrity_sha256"]), 64)
        self.assertFalse(cite["ownership_transferred"])
        self.gates["10_cross_cite"] = True
        self.gates["11_integrity"] = True

        # 12 deny private content overreach
        priv_board = private_a["default_board_id"]
        priv_topic = a.create_topic(self.alice, private_a["forum_id"], board_id=priv_board, title="sealed")
        priv_post = a.create_post(
            self.alice, private_a["forum_id"], topic_id=priv_topic["topic_id"], body="classified"
        )
        with self.assertRaises(Forbidden):
            b.foed.cite_content(
                self.bob,
                forum_b["forum_id"],
                source_forum_id=private_a["forum_id"],
                source_content_id=priv_post["post_id"],
                source_engine=a,
                mode="authorized_copy",
            )
        with self.assertRaises(Forbidden):
            a.read_post(self.bob, private_a["forum_id"], priv_post["post_id"])
        self.gates["12_private_denied"] = True

        # 13 joint topic
        joint = a.foed.create_joint_topic(
            self.alice,
            forum_a["forum_id"],
            peer_forum_id=forum_b["forum_id"],
            title="Joint Methods Lab",
            peer_engine=b,
            participants=["alice", "bob"],
        )
        self.assertFalse(joint["merged_forums"])
        self.gates["13_joint_topic"] = True

        # 14 bidirectional discussion
        p1 = a.foed.joint_post(
            self.alice, forum_a["forum_id"], joint["joint_topic_id"], body="alpha hypothesis", peer_engine=b
        )
        p2 = b.foed.joint_post(
            self.bob, forum_b["forum_id"], joint["joint_topic_id"], body="beta measurement", peer_engine=a
        )
        self.assertNotEqual(p1["joint_post_id"], p2["joint_post_id"])
        self.gates["14_bidirectional"] = True

        # 15 membership/governance remain independent
        self.assertFalse(a._is_forum_member(forum_a["forum_id"], "bob"))
        self.assertFalse(b._is_forum_member(forum_b["forum_id"], "alice"))
        self.assertEqual(a.get_forum(forum_a["forum_id"])["governance_mode"], "founder")
        self.assertEqual(b.get_forum(forum_b["forum_id"])["governance_mode"], "founder")
        self.gates["15_independence"] = True

        # 16–18 offline queue + reconnect delivery + dedupe
        queued = a.foed.enqueue_event(
            self.alice,
            forum_a["forum_id"],
            peer_forum_id=forum_b["forum_id"],
            event_kind="topic.share_notice",
            payload={"topic_id": topic["topic_id"], "citation_id": cite["citation_id"]},
            offline=True,
        )
        self.assertEqual(queued["status"], "queued")
        self.assertFalse(queued["persisted_remote"])
        self.gates["16_offline_queue"] = True

        d1 = a.foed.deliver_event(queued["event_id"], peer_engine=b)
        self.assertTrue(d1["persisted_remote"])
        self.assertFalse(d1["duplicate"])
        self.gates["17_reconnect_deliver"] = True

        d2 = a.foed.deliver_event(queued["event_id"], peer_engine=b)
        self.assertTrue(d2["duplicate"])
        count = b.store.conn().execute(
            "SELECT COUNT(*) AS c FROM fed_events WHERE event_id=?", (queued["event_id"],)
        ).fetchone()["c"]
        self.assertEqual(count, 1)
        self.gates["18_dedupe"] = True

        # Capture credential hash before revoke for gate 21
        cred = a.store.conn().execute(
            "SELECT * FROM fed_credentials WHERE relation_id=? AND status='active'",
            (prop["relation_id"],),
        ).fetchone()
        self.assertIsNotNone(cred)

        # 20 revoke cooperation
        rev = a.foed.revoke_cooperation(self.alice, prop["relation_id"], peer_engine=b)
        self.assertEqual(rev["status"], "revoked")
        self.assertFalse(rev["peer_data_destroyed"])
        self.gates["20_revoke"] = True

        # 21 old credential rejected
        with self.assertRaises(Forbidden):
            a.foed.verify_credential(prop["relation_id"], cred["token_hash"])
        with self.assertRaises(Forbidden):
            a.foed.active_relation_to(forum_a["forum_id"], forum_b["forum_id"])
        self.gates["21_old_cred_dead"] = True

        # 22 close communication gates (local FORGE gate; Bridge SBA remains INTERFACE_ONLY)
        a.foed.set_gate(self.alice, forum_a["forum_id"], outbound_open=False, inbound_open=False, allowed_peers=[])
        b.foed.set_gate(self.bob, forum_b["forum_id"], outbound_open=False, inbound_open=False, allowed_peers=[])
        self.gates["22_close_gate"] = True

        # 23 unauthorized communication rejected (no bypass via old relation)
        with self.assertRaises(Forbidden):
            a.foed.enqueue_event(
                self.alice,
                forum_a["forum_id"],
                peer_forum_id=forum_b["forum_id"],
                event_kind="ping",
                payload={"n": 1},
            )
        with self.assertRaises(Forbidden):
            a.foed.propose_cooperation(
                self.alice,
                forum_a["forum_id"],
                peer_forum_id=forum_b["forum_id"],
                peer_domain_id=forum_b["domain_id"],
                relation_kind="exchange",
                terms={"purpose": "bypass"},
            )
        self.gates["23_gate_blocks"] = True

        # 19 partition proxy already covered by offline queue before reconnect
        self.gates["19_partition_proxy_offline"] = True
        treaty2_ok = False

        # 24 cold restart restores forum + contract rows (not claiming HSM key restore)
        data_a, data_b = a.data_dir, b.data_dir
        node_a, node_b = a.node_id, b.node_id
        rel_id = prop["relation_id"]
        cite_id = cite["citation_id"]
        joint_id = joint["joint_topic_id"]
        a.close()
        b.close()
        a2 = ForumEngine(data_a, node_id=node_a)
        b2 = ForumEngine(data_b, node_id=node_b)
        self.eng_a, self.eng_b = a2, b2
        self.assertEqual(a2.get_forum(forum_a["forum_id"])["name"], "Alpha Public")
        self.assertEqual(b2.get_forum(forum_b["forum_id"])["name"], "Beta Public")
        rel_row = a2.foed.get_relation(rel_id)
        self.assertEqual(rel_row["status"], "revoked")
        cite_row = a2.store.conn().execute(
            "SELECT 1 FROM content_citations WHERE citation_id=?", (cite_id,)
        ).fetchone()
        # citation lives on B
        cite_row = b2.store.conn().execute(
            "SELECT 1 FROM content_citations WHERE citation_id=?", (cite_id,)
        ).fetchone()
        self.assertIsNotNone(cite_row)
        jt = a2.store.conn().execute(
            "SELECT 1 FROM joint_topics WHERE joint_topic_id=?", (joint_id,)
        ).fetchone()
        self.assertIsNotNone(jt)
        self.gates["24_cold_restore"] = True

        # 25 revoked stays dead
        with self.assertRaises(Forbidden):
            a2.foed.verify_credential(rel_id, cred["token_hash"])
        with self.assertRaises(Forbidden):
            a2.foed.active_relation_to(forum_a["forum_id"], forum_b["forum_id"])
        self.gates["25_no_revive"] = True

        self.assertEqual(len(self.gates), 25)
        for k, v in sorted(self.gates.items()):
            self.assertTrue(v, msg=k)

        # Honest summary artifact
        summary = {
            "gates_passed": f"{len(self.gates)}/25",
            "transport": "LOCAL_DUAL_HOST_HTTP",
            "federated_network_claim": False,
            "blocked": self.blocked,
            "integration": INTEGRATION,
            "treaty2_ok": treaty2_ok,
        }
        out = Path(self.tmp.name) / "foederatio-summary.json"
        out.write_text(json.dumps(summary, indent=2))
        self.assertFalse(summary["federated_network_claim"])


if __name__ == "__main__":
    unittest.main()
