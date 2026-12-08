"""PROBATIO information-sovereignty adversarial — Prisma 57c5aa9 LIVE_PARTIAL boundary."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

PRISMA_BRIDGE = Path.home() / "Veltrix-Veritas/environments/prisma-sovereign-57c5aa9/target/debug/prisma-bridge"
EVOLUTIO_SRC = Path.home() / "Veltrix-Evolutio-Core/src"
PRISMA_FREEZE = "57c5aa979d755a3119dc63cbc8a5bdafae018a78"


@unittest.skipUnless(PRISMA_BRIDGE.is_file(), "prisma-bridge 57c5aa9 absent")
class TestProbatioPrismaAdversarial(unittest.TestCase):
    """LIVE_PARTIAL: grant/revoke/read partition checks — not full matrix PASS."""

    def setUp(self):
        sys.path.insert(0, str(EVOLUTIO_SRC))
        from evolutio.prisma_client import PrismaClient

        self.tmp = tempfile.TemporaryDirectory(prefix="probatio-prisma-")
        self.client = PrismaClient(bridge=PRISMA_BRIDGE)
        self.container = Path(self.tmp.name) / "c.prsm.bin"
        self.pw = "probatio-adv-only"
        self.client.create(self.container, password=self.pw, kdf="test-only")
        self.oid = self.client.import_bytes(
            self.container,
            self.pw,
            partition="private",
            name="secret-doc",
            data=b"TOPSECRET-BODY",
            tmp_dir=Path(self.tmp.name) / "tmp",
        )

    def tearDown(self):
        self.tmp.cleanup()

    def test_outsider_private_denied(self):
        with self.assertRaises(Exception):
            self.client.read(self.container, self.pw, "outsider", "private", self.oid)

    def test_grant_then_revoke_denies(self):
        # Public partition cycle (matches NATIVITAS auth cycle semantics)
        pub = Path(self.tmp.name) / "pub.prsm.bin"
        self.client.create(pub, password=self.pw, kdf="test-only")
        oid = self.client.import_bytes(
            pub, self.pw, partition="public", name="pub-doc", data=b"pub-body", tmp_dir=Path(self.tmp.name) / "tmp2"
        )
        self.client.grant(pub, self.pw, "bob", "public", "read")
        data = self.client.read(pub, self.pw, "bob", "public", oid)
        self.assertEqual(data, b"pub-body")
        self.client.revoke(pub, self.pw, "bob", "public", "read")
        with self.assertRaises(Exception):
            self.client.read(pub, self.pw, "bob", "public", oid)

    def test_verify_does_not_leak_body(self):
        out = self.client.verify(self.container, self.pw)
        self.assertNotIn("TOPSECRET-BODY", out)

    def test_mac_tamper_rejected(self):
        raw = self.container.read_bytes()
        flipped = bytearray(raw)
        mid = max(len(flipped) // 2, 1)
        flipped[mid] ^= 0xFF
        bad = Path(self.tmp.name) / "tampered.prsm.bin"
        bad.write_bytes(bytes(flipped))
        with self.assertRaises(Exception):
            self.client.verify(bad, self.pw)

    def test_governance_privilege_does_not_auto_disclose(self):
        """FORGE founder status must not imply Prisma private read without grant."""
        from forge.engine import ForumEngine

        eng = ForumEngine(Path(self.tmp.name) / "forge", node_id="probatio-prisma-gov")
        alice = eng.principal("alice", can_create_forum=True)
        f = eng.create_forum(alice, name="PrivGov", purpose="pg", visibility="private")
        self.assertNotEqual(f["forum_id"], f["domain_id"])
        with self.assertRaises(Exception):
            self.client.read(self.container, self.pw, "alice", "private", self.oid)
        eng.close()

    def test_live_partial_boundary_recorded(self):
        boundary = {
            "freeze": PRISMA_FREEZE,
            "full_prisma_permission_matrix_pass": False,
            "live_partial": True,
            "exercised": [
                "private_outsider_deny",
                "grant_revoke",
                "verify_no_body_leak",
                "mac_tamper",
                "gov_privilege_no_auto_disclose",
            ],
        }
        out = ROOT / "evidence" / "probatio" / "prisma-live-partial.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(boundary, indent=2) + "\n")
        self.assertFalse(boundary["full_prisma_permission_matrix_pass"])


if __name__ == "__main__":
    unittest.main()
