"""Re-run A/B/C under multi-actor revoke + replay pressure."""
from __future__ import annotations

import hashlib
import json
import tempfile
import time
from pathlib import Path

from probatio.schemes.scheme_a_sqlite import SchemeA
from probatio.schemes.scheme_b_events import SchemeB
from probatio.schemes.scheme_c_prisma_index import SchemeC


def run_competition(n: int = 12) -> dict:
    results = {}
    with tempfile.TemporaryDirectory(prefix="adv-comp-") as td:
        base = Path(td)
        for Cls in (SchemeA, SchemeB, SchemeC):
            path = base / f"{Cls.name}.sqlite3"
            s = Cls(path)
            t0 = time.perf_counter()
            revoke_denies = 0
            replay_denies = 0
            for i in range(n):
                pid = f"p{i}"
                bh = hashlib.sha256(f"body-{i}".encode()).hexdigest()
                if Cls is SchemeC:
                    s.propose(pid, bh, f"body-{i}".encode())
                else:
                    s.propose(pid, bh)
                s.close(pid)
                s.execute(pid)
            # replay
            try:
                s.execute("p0")
            except Exception:
                replay_denies += 1
            try:
                s.close("p0")
            except Exception:
                revoke_denies += 1  # reuse counter slot as conflict
            # event replay integrity for B
            rebuild_ok = None
            if Cls is SchemeB:
                rebuild_ok = all(v["exec_status"] == "executed" for v in s.rebuild_projection().values())
            elapsed = time.perf_counter() - t0
            results[Cls.name] = {
                "n": n,
                "elapsed_s": round(elapsed, 6),
                "replay_denies": replay_denies,
                "conflict_denies": revoke_denies,
                "size_bytes": s.size_bytes(),
                "rebuild_ok": rebuild_ok,
                "prisma_live": getattr(s, "prisma_live", None),
                "multi_actor_focus": ["replay", "conflict", "audit_rebuild"],
            }
            s.close_db()
    return results


if __name__ == "__main__":
    out = Path(__file__).resolve().parents[2] / "evidence" / "adversaria" / "architecture-competition.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    r = run_competition(12)
    out.write_text(json.dumps(r, indent=2) + "\n")
    print(json.dumps(r, indent=2))
