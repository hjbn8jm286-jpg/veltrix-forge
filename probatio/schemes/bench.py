"""Benchmark three PROBATIO schemes under identical workload."""
from __future__ import annotations

import hashlib
import json
import tempfile
import time
from pathlib import Path

from .scheme_a_sqlite import SchemeA
from .scheme_b_events import SchemeB
from .scheme_c_prisma_index import SchemeC


def run_bench(n: int = 40) -> dict:
    results = {}
    with tempfile.TemporaryDirectory(prefix="probatio-bench-") as td:
        base = Path(td)
        for Cls, extra in (
            (SchemeA, {}),
            (SchemeB, {}),
            (SchemeC, {}),
        ):
            path = base / f"{Cls.name}.sqlite3"
            s = Cls(path)
            t0 = time.perf_counter()
            for i in range(n):
                pid = f"p{i}"
                body = f"body-{i}".encode()
                bh = hashlib.sha256(body).hexdigest()
                if Cls is SchemeC:
                    s.propose(pid, bh, body)
                else:
                    s.propose(pid, bh)
                s.close(pid)
                s.execute(pid)
            # conflict attempts
            conflicts = 0
            try:
                s.close("p0")
            except Exception:
                conflicts += 1
            try:
                s.execute("p0")
            except Exception:
                conflicts += 1
            elapsed = time.perf_counter() - t0
            rebuild_ok = None
            if Cls is SchemeB:
                proj = s.rebuild_projection()
                rebuild_ok = all(v["exec_status"] == "executed" for v in proj.values())
            results[Cls.name] = {
                "n": n,
                "elapsed_s": round(elapsed, 6),
                "ops_per_s": round((n * 3) / elapsed, 2) if elapsed else None,
                "writes_counted": s.writes,
                "size_bytes": s.size_bytes(),
                "conflict_denies": conflicts,
                "rebuild_ok": rebuild_ok,
                "prisma_live": getattr(s, "prisma_live", None),
            }
            s.close_db()
    return results


if __name__ == "__main__":
    out = Path(__file__).resolve().parents[2] / "evidence" / "probatio" / "architecture-bench.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    r = run_bench(30)
    # Cap Scheme C prisma calls if too slow — already n=30
    out.write_text(json.dumps(r, indent=2) + "\n")
    print(json.dumps(r, indent=2))
