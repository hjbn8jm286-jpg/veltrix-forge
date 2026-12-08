"""FORGE Phase 5A NATIVITAS READINESS — not Native LIVE.

Verifies portable boundaries, Prisma authorization cycle, and honest BLOCKED matrix.
Does not claim Native EL0/IPC/GUI PASS.
"""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from forge import __nativitas_5b__, __phase__  # noqa: E402
from forge.engine import ForumEngine  # noqa: E402
from forge.portable import layer_inventory, portable_status  # noqa: E402


class TestForgeNativitas5A(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="forge-nativitas-5a-")
        self.eng = ForumEngine(Path(self.tmp.name) / "node", node_id="forge-nativitas-5a")
        self.alice = self.eng.principal("alice", can_create_forum=True)

    def tearDown(self):
        self.eng.close()
        self.tmp.cleanup()

    def test_phase5a_readiness_gates(self):
        self.assertEqual(__phase__, "PHASE5A-NATIVITAS-READINESS")
        self.assertEqual(__nativitas_5b__, "STANDBY")

        # Portable core boundaries present; Host still live
        status = portable_status()
        self.assertEqual(status.host_runtime, "LIVE")
        self.assertEqual(status.vos_native_adapter, "BLOCKED")
        self.assertEqual(status.native_ipc, "BLOCKED")
        self.assertEqual(status.native_gui, "BLOCKED")
        self.assertFalse(status.second_database)
        layers = layer_inventory()
        self.assertIn("forum_domain_core", layers)
        self.assertIn("vos_native_adapter", layers)

        # Historical Host path still works (no rewrite)
        forum = self.eng.create_forum(
            self.alice,
            name="Nativitas Probe",
            purpose="5A readiness only",
            visibility="public",
            governance_mode="founder",
        )
        self.assertNotEqual(forum["forum_id"], forum["domain_id"])

        # Prisma authorization cycle (real bridge) — partial, not full matrix PASS
        auth = self.eng.intel.prisma_authorization_cycle()
        self.assertEqual(auth["status"], "LIVE_PARTIAL")
        self.assertTrue(auth["granted_read_ok"])
        self.assertTrue(auth["revoked_read_denied"])
        self.assertTrue(auth["private_outsider_denied"])
        self.assertFalse(auth["full_prisma_permission_matrix_pass"])

        # Ecosystem honesty
        integ = self.eng.intel.integration
        self.assertEqual(integ.get("cross_node_qemu_wan"), "BLOCKED")
        self.assertIn(integ.get("vhub"), ("BLOCKED_NO_WORKSPACE", "BLOCKED"))
        self.assertNotEqual(integ.get("persona_uer"), "LIVE_CLOSED_LOOP")

        # 5B standby marker
        summary = {
            "phase": "5A",
            "native_el0": "BLOCKED",
            "native_ipc": "BLOCKED",
            "native_gui": "BLOCKED",
            "native_prisma_business_loop": "NOT_CLAIMED",
            "prisma_auth_cycle": "LIVE_PARTIAL",
            "nativitas_5b": "STANDBY",
            "integration": integ,
        }
        Path(self.tmp.name).joinpath("5a-summary.json").write_text(json.dumps(summary, indent=2))
        self.assertEqual(summary["nativitas_5b"], "STANDBY")


if __name__ == "__main__":
    unittest.main()
