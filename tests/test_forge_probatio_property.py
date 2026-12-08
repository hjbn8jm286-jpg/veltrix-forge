"""PROBATIO property tests: random governance sequences with reproducible seeds."""
from __future__ import annotations

import random
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from forge.engine import ForumEngine  # noqa: E402
from forge.errors import Forbidden, NotFound, ValidationError  # noqa: E402


OPS = (
    "join_bob",
    "join_cara",
    "propose",
    "vote_alice",
    "vote_bob",
    "close",
    "execute",
    "revoke_bob",
    "dup_execute",
    "forbidden_propose",
)


class TestProbatioProperty(unittest.TestCase):
    def _run_seed(self, seed: int, steps: int = 40) -> dict:
        rng = random.Random(seed)
        tmp = tempfile.TemporaryDirectory(prefix=f"probatio-prop-{seed}-")
        eng = ForumEngine(Path(tmp.name) / "n", node_id=f"prop-{seed}")
        alice = eng.principal("alice", can_create_forum=True)
        bob = eng.principal("bob")
        cara = eng.principal("cara")
        forum = eng.create_forum(
            alice, name="P", purpose="property", visibility="public", governance_mode="joint"
        )
        fid = forum["forum_id"]
        open_props: list[str] = []
        resolutions: list[str] = []
        joined = {"bob": False, "cara": False}
        log: list[str] = []
        try:
            for i in range(steps):
                op = rng.choice(OPS)
                log.append(op)
                try:
                    if op == "join_bob" and not joined["bob"]:
                        req = eng.request_join(bob, fid)
                        if req.get("status") == "pending":
                            eng.approve_join(alice, req["request_id"])
                        joined["bob"] = True
                    elif op == "join_cara" and not joined["cara"]:
                        req = eng.request_join(cara, fid)
                        if req.get("status") == "pending":
                            eng.approve_join(alice, req["request_id"])
                        joined["cara"] = True
                    elif op == "propose":
                        p = eng.gov.create_proposal(
                            alice, fid, kind="policy.note", body={"text": f"t{i}", "seed": seed}
                        )
                        open_props.append(p["proposal_id"])
                    elif op == "vote_alice" and open_props:
                        pid = open_props[-1]
                        try:
                            eng.gov.cast_vote(alice, pid, choice=rng.choice(["aye", "nay", "abstain"]))
                        except Forbidden:
                            pass
                    elif op == "vote_bob" and open_props and joined["bob"]:
                        pid = open_props[-1]
                        try:
                            eng.gov.cast_vote(bob, pid, choice=rng.choice(["aye", "nay", "abstain"]))
                        except Forbidden:
                            pass
                    elif op == "close" and open_props:
                        pid = open_props.pop()
                        try:
                            r = eng.gov.close_and_resolve(alice, pid)
                            resolutions.append(r["resolution_id"])
                        except Forbidden:
                            pass
                    elif op == "execute" and resolutions:
                        rid = resolutions[-1]
                        try:
                            eng.gov.execute_resolution(alice, rid)
                        except Forbidden:
                            pass
                    elif op == "dup_execute" and resolutions:
                        rid = resolutions[-1]
                        try:
                            eng.gov.execute_resolution(alice, rid)
                            eng.gov.execute_resolution(alice, rid)
                            raise AssertionError("double execute succeeded")
                        except Forbidden:
                            pass
                    elif op == "revoke_bob" and joined["bob"]:
                        eng.revoke_member(alice, fid, "bob")
                        joined["bob"] = False
                    elif op == "forbidden_propose":
                        try:
                            eng.gov.create_proposal(alice, fid, kind="grant_decrypt", body={})
                            raise AssertionError("forbidden propose accepted")
                        except Forbidden:
                            pass
                except (Forbidden, NotFound, ValidationError):
                    pass
            # Invariant probes
            for row in eng.store.conn().execute("SELECT forum_id, domain_id FROM forums"):
                self.assertNotEqual(row["forum_id"], row["domain_id"])
            for pid, in eng.store.conn().execute("SELECT proposal_id FROM proposals").fetchall():
                n = eng.store.conn().execute(
                    "SELECT COUNT(*) AS c FROM resolutions WHERE proposal_id=?", (pid,)
                ).fetchone()["c"]
                self.assertLessEqual(n, 1)
            for row in eng.store.conn().execute(
                "SELECT execution_status, status FROM resolutions WHERE execution_status='executed'"
            ):
                self.assertEqual(row["status"], "passed")
            return {"seed": seed, "ok": True, "log": log}
        finally:
            eng.close()
            tmp.cleanup()

    def test_random_seeds(self):
        cex_dir = ROOT / "evidence" / "probatio" / "property-cex"
        cex_dir.mkdir(parents=True, exist_ok=True)
        failures = []
        for seed in range(20):
            try:
                self._run_seed(seed, steps=50)
            except Exception as e:
                failures.append((seed, str(e)))
                (cex_dir / f"seed-{seed}.txt").write_text(f"{e}\n")
        self.assertEqual(failures, [], msg=str(failures))


if __name__ == "__main__":
    unittest.main()
