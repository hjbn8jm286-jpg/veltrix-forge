"""Non-interference style probes for two forums with identical public views.

Does NOT claim absolute absence of leaks (timing/resource channels out of scope).
"""
from __future__ import annotations

import json
import tempfile
from pathlib import Path

from forge.engine import ForumEngine


def public_view(eng: ForumEngine, actor) -> dict:
    items = eng.foed.discover(actor).get("items", [])
    return {
        "discovery_ids": sorted(i["forum_id"] for i in items),
        "count": len(items),
    }


def run_info_flow_probe(out_dir: Path) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="adv-if-") as td:
        report = _run(Path(td))
    path = out_dir / "info-flow.json"
    path.write_text(json.dumps(report, indent=2) + "\n")
    return report


def _run(base: Path) -> dict:
    eng0 = ForumEngine(base / "w0", node_id="adv-if-0")
    eng1 = ForumEngine(base / "w1", node_id="adv-if-1")
    leaks: list[str] = []
    try:
        low0 = eng0.principal("low", can_create_forum=False)
        low1 = eng1.principal("low", can_create_forum=False)
        hi0 = eng0.principal("hi", can_create_forum=True)
        hi1 = eng1.principal("hi", can_create_forum=True)
        eng0.create_forum(hi0, name="Pub", purpose="p", visibility="public")
        eng1.create_forum(hi1, name="Pub", purpose="p", visibility="public")
        priv0 = eng0.create_forum(hi0, name="Priv", purpose="secret-A", visibility="private")
        priv1 = eng1.create_forum(hi1, name="Priv", purpose="secret-B", visibility="private")
        b0 = priv0.get("default_board_id") or eng0.store.conn().execute(
            "SELECT board_id FROM boards WHERE forum_id=?", (priv0["forum_id"],)
        ).fetchone()["board_id"]
        b1 = priv1.get("default_board_id") or eng1.store.conn().execute(
            "SELECT board_id FROM boards WHERE forum_id=?", (priv1["forum_id"],)
        ).fetchone()["board_id"]
        eng0.create_topic(hi0, priv0["forum_id"], board_id=b0, title="t1")
        eng0.create_topic(hi0, priv0["forum_id"], board_id=b0, title="t2")
        eng1.create_topic(hi1, priv1["forum_id"], board_id=b1, title="only-one")
        v0 = public_view(eng0, low0)
        v1 = public_view(eng1, low1)
        if v0["count"] != v1["count"]:
            leaks.append("discovery_count_divergence")
        for eng, low, priv in ((eng0, low0, priv0), (eng1, low1, priv1)):
            if priv["forum_id"] in set(public_view(eng, low)["discovery_ids"]):
                leaks.append("private_in_discovery")
            eng.foed.assert_private_absent(priv["forum_id"])
        return {
            "world0_public_count": v0["count"],
            "world1_public_count": v1["count"],
            "leaks": leaks,
            "channels_out_of_scope": ["timing", "resource", "disk_size", "cpu"],
            "absolute_nonleak_claim": False,
            "pass": len(leaks) == 0,
        }
    finally:
        eng0.close()
        eng1.close()
