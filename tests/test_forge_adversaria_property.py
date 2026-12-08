"""ADVERSARIA seeded multi-forum property sequences."""
from __future__ import annotations

import random
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from adversaria.models.multi_forum_fsm import (  # noqa: E402
    ActionError,
    act_activate_relation,
    act_admit,
    act_cross_revise_denied,
    act_decision,
    act_execute_decision,
    act_observe,
    act_partition,
    act_heal_partition,
    act_propose_relation,
    act_revoke_member,
    act_revise_charter,
    check_world_invariants,
    initial_world,
)


OPS = (
    "admit_bob_a",
    "revoke_bob_a",
    "revise_a",
    "cross_charter",
    "rel_ab",
    "activate_rel",
    "partition",
    "heal",
    "observe_c",
    "decision",
    "execute",
    "stale_decision",
    "bot_admit",
)


class TestAdversariaProperty(unittest.TestCase):
    def _run(self, seed: int, steps: int = 40) -> None:
        rng = random.Random(seed)
        w = initial_world()
        log = []
        open_rel = None
        open_dec = None
        for _ in range(steps):
            op = rng.choice(OPS)
            log.append(op)
            try:
                if op == "admit_bob_a":
                    w = act_admit(w, "frm_a", "bob")
                elif op == "revoke_bob_a":
                    w = act_revoke_member(w, "frm_a", "bob")
                elif op == "revise_a":
                    w = act_revise_charter(w, "alice", "frm_a")
                elif op == "cross_charter":
                    act_cross_revise_denied(w, "alice", "frm_a", "frm_b")
                elif op == "rel_ab":
                    w = act_propose_relation(w, "alice", "frm_a", "frm_b")
                    open_rel = next(r.rid for r in w.relations if r.status == "proposed")
                elif op == "activate_rel" and open_rel:
                    w = act_activate_relation(w, open_rel, "bob")
                    open_rel = None
                elif op == "partition":
                    w = act_partition(w, {"frm_a"})
                elif op == "heal":
                    w = act_heal_partition(w)
                elif op == "observe_c":
                    w = act_observe(w, "outsider", "frm_c")
                elif op == "decision":
                    did = f"d{seed}-{len(log)}"
                    oid = f"o{seed}-{len(log)}"
                    w = act_decision(w, "frm_a", "alice", did, oid, "policy.note", "live:alice")
                    open_dec = did
                elif op == "execute" and open_dec:
                    w = act_execute_decision(w, open_dec, "alice")
                    open_dec = None
                elif op == "stale_decision":
                    act_decision(w, "frm_a", "alice", "sx", f"sox{len(log)}", "policy.note", "hist:x")
                elif op == "bot_admit":
                    act_admit(w, "frm_a", "botx", "member", "bot")
            except ActionError:
                pass
            bad = check_world_invariants(w)
            if bad:
                raise AssertionError(f"seed={seed} bad={bad} log={log}")

    def test_seeds(self):
        cex = ROOT / "evidence" / "adversaria" / "cex"
        cex.mkdir(parents=True, exist_ok=True)
        failures = []
        for seed in range(15):
            try:
                self._run(seed)
            except Exception as e:
                failures.append((seed, str(e)))
                (cex / f"seed-{seed}.txt").write_text(f"{e}\n")
        self.assertEqual(failures, [], msg=str(failures))


if __name__ == "__main__":
    unittest.main()
