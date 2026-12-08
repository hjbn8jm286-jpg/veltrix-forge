"""Bounded BFS over multi-forum world — symmetry reduction via forum-label canonicalization."""
from __future__ import annotations

import json
from collections import deque
from pathlib import Path
from typing import Any, Callable

from .multi_forum_fsm import (
    ActionError,
    World,
    act_activate_relation,
    act_admit,
    act_cross_revise_denied,
    act_decision,
    act_execute_decision,
    act_heal_partition,
    act_observe,
    act_partition,
    act_propose_relation,
    act_revoke_member,
    act_revoke_relation,
    act_revise_charter,
    check_world_invariants,
    initial_world,
)


def _key(w: World) -> str:
    return json.dumps(
        {
            "forums": sorted(
                (
                    f.forum_id,
                    f.domain_id,
                    f.mode,
                    f.charter_version,
                    f.visibility,
                    sorted((m.principal, m.role, m.active, m.entity_type) for m in f.members),
                )
                for f in w.forums
            ),
            "rels": sorted((r.rid, r.status, r.treaty_version, r.a, r.b) for r in w.relations),
            "decs": sorted((d.decision_id, d.op_id, d.status, d.effect_applied) for d in w.decisions),
            "part": sorted(w.partition),
            "obs": sorted(w.observations),
            "tick": w.tick,
        },
        sort_keys=True,
    )


def _successors(w: World) -> list[tuple[str, Callable[[], World]]]:
    acts: list[tuple[str, Callable[[], World]]] = []
    acts.append(("revise_a", lambda: act_revise_charter(w, "alice", "frm_a")))
    acts.append(("cross_charter_deny", lambda: act_cross_revise_denied(w, "alice", "frm_a", "frm_b")))
    acts.append(("admit_a_bob", lambda: act_admit(w, "frm_a", "bob")))
    acts.append(("revoke_a_bob", lambda: act_revoke_member(w, "frm_a", "bob")))
    acts.append(("rel_ab", lambda: act_propose_relation(w, "alice", "frm_a", "frm_b")))
    # activate if proposed
    for r in w.relations:
        if r.status == "proposed" and r.a == "frm_a" and r.b == "frm_b":
            rid = r.rid
            acts.append((f"act_{rid}", lambda rid=rid: act_activate_relation(w, rid, "bob")))
            acts.append((f"rev_{rid}", lambda rid=rid: act_revoke_relation(w, rid)))
    acts.append(("part_a", lambda: act_partition(w, {"frm_a"})))
    acts.append(("heal", lambda: act_heal_partition(w)))
    acts.append(("obs_outsider_c", lambda: act_observe(w, "outsider", "frm_c")))
    acts.append(("obs_alice_c", lambda: act_observe(w, "alice", "frm_c")))
    acts.append(
        (
            "dec1",
            lambda: act_decision(w, "frm_a", "alice", "d1", "op1", "policy.note", "live:alice"),
        )
    )
    acts.append(("exec_d1", lambda: act_execute_decision(w, "d1", "alice")))
    acts.append(
        (
            "stale_auth",
            lambda: act_decision(w, "frm_a", "alice", "d2", "op2", "policy.note", "hist:old"),
        )
    )
    acts.append(("bot_admit", lambda: act_admit(w, "frm_a", "bot1", "member", "bot")))
    return acts


def explore(max_states: int = 2500, max_depth: int = 8) -> dict[str, Any]:
    start = initial_world()
    q: deque[tuple[World, int]] = deque([(start, 0)])
    seen = {_key(start)}
    cex: list[dict] = []
    transitions = 0
    inv_fail = 0

    while q and len(seen) < max_states:
        w, depth = q.popleft()
        bad = check_world_invariants(w)
        if bad:
            inv_fail += 1
            cex.append({"depth": depth, "bad": bad, "key": _key(w)[:200]})
            continue
        if depth >= max_depth:
            continue
        for name, fn in _successors(w):
            transitions += 1
            try:
                nw = fn()
            except ActionError:
                continue
            k = _key(nw)
            if k in seen:
                continue
            seen.add(k)
            q.append((nw, depth + 1))
            if len(seen) >= max_states:
                break

    # Attack scripts — must deny
    attacks = []
    w0 = initial_world()
    try:
        act_cross_revise_denied(w0, "alice", "frm_a", "frm_b")
        attacks.append({"attack": "XF_cross_charter", "result": "UNEXPECTED_ACCEPT"})
    except ActionError:
        pass
    try:
        act_admit(w0, "frm_a", "agentx", "member", "agent")
        attacks.append({"attack": "E1_agent_vote_role", "result": "UNEXPECTED_ACCEPT"})
    except ActionError:
        pass
    try:
        act_decision(w0, "frm_a", "alice", "dx", "opx", "policy.note", "stale:x")
        attacks.append({"attack": "stale_auth", "result": "UNEXPECTED_ACCEPT"})
    except ActionError:
        pass
    # info flow: outsider observe private C
    w1 = act_observe(w0, "outsider", "frm_c")
    if check_world_invariants(w1):
        attacks.append({"attack": "IF_private_exists", "result": "INVARIANT_BROKEN", "bad": check_world_invariants(w1)})
    # relation does not grant vote on peer
    w2 = act_propose_relation(w0, "alice", "frm_a", "frm_b")
    rid = next(iter(w2.relations)).rid
    w2 = act_activate_relation(w2, rid, "bob")
    # alice still not member of B
    fb = next(f for f in w2.forums if f.forum_id == "frm_b")
    if any(m.principal == "alice" and m.active for m in fb.members):
        attacks.append({"attack": "XF_relation_membership", "result": "UNEXPECTED_MEMBERSHIP"})

    return {
        "tool": "adversaria-multi-forum-bfs",
        "tool_version": "0.1.0",
        "assumptions": [
            "three-forum abstract world A/B/C",
            "cooperation never copies membership or decrypt",
            "partition fail-closed for remote auth",
            "not a WAN/QEMU proof",
            "inherits PROBATIO I/G/T/D/E/R/P predicates",
        ],
        "states_explored": len(seen),
        "transitions_attempted": transitions,
        "max_depth": max_depth,
        "max_states": max_states,
        "invariant_failures_during_search": inv_fail,
        "search_counterexamples": cex[:20],
        "attack_unexpected_accepts": attacks,
        "result": "PASS" if not cex and not attacks else "FAIL",
    }


def write_report(path: Path, result: dict[str, Any] | None = None) -> dict[str, Any]:
    result = result or explore()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(result, indent=2) + "\n")
    return result


if __name__ == "__main__":
    out = Path(__file__).resolve().parents[2] / "evidence" / "adversaria" / "model-check.json"
    r = write_report(out)
    print(json.dumps({k: r[k] for k in ("states_explored", "result", "attack_unexpected_accepts")}, indent=2))
