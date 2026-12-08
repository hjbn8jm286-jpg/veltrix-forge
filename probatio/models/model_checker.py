"""Finite-state exploration of governance_fsm invariants (PROBATIO).

Tool: pure-Python BFS (no TLC installed). Records states explored and counterexamples.
"""
from __future__ import annotations

import json
from collections import deque
from dataclasses import asdict
from pathlib import Path
from typing import Any, Callable

from .governance_fsm import (
    ActionError,
    GovState,
    act_admit,
    act_close,
    act_delegate,
    act_execute,
    act_propose,
    act_revoke_delegation,
    act_revoke_member,
    act_tamper_body,
    act_vote,
    check_invariants,
    initial_state,
)


def _freeze_key(s: GovState) -> str:
    # compact canonical key
    return json.dumps(
        {
            "cv": s.charter_version,
            "mode": s.governance_mode,
            "members": sorted((m.principal, m.role, m.active, m.entity_type) for m in s.members),
            "props": sorted(
                (p.pid, p.status, p.kind, p.body_hash, sorted(p.votes), sorted(p.snapshot))
                for p in s.proposals
            ),
            "res": sorted(
                (r.rid, r.status, r.execution_status, r.effect_applied, r.charter_version)
                for r in s.resolutions
            ),
            "dlg": sorted((d.did, d.grantee, d.active, sorted(d.scopes)) for d in s.delegations),
            "runs": s.runs_used,
            "lm": s.live_market,
        },
        sort_keys=True,
    )


Transition = tuple[str, Callable[[GovState], GovState]]


def enabled_actions(s: GovState) -> list[Transition]:
    acts: list[Transition] = []
    # admit bob/cara/bot variants once
    if not s.member("bob"):
        acts.append(("admit_bob_member", lambda st: act_admit(st, "bob", "member")))
    if not s.member("cara"):
        acts.append(("admit_cara_member", lambda st: act_admit(st, "cara", "member")))
    # illegal bot vote role — should fail; still try for coverage of error path (not a state transition)
    # propose
    open_count = sum(1 for p in s.proposals if p.status == "open")
    if open_count < 2:
        pid = f"p{len(s.proposals)}"
        acts.append(
            (
                f"propose_{pid}",
                lambda st, pid=pid: act_propose(st, "alice", pid, "policy.note", f"body-{pid}"),
            )
        )
        acts.append(
            (
                f"propose_mode_{pid}",
                lambda st, pid=pid: act_propose(
                    st, "alice", pid + "m", "change_governance_mode", "mode:hybrid", decision_rule="member_majority"
                ),
            )
        )
    for p in s.proposals:
        if p.status != "open":
            continue
        for actor in p.snapshot:
            if not any(v[0] == actor for v in p.votes):
                for ch in ("aye", "nay", "abstain"):
                    acts.append(
                        (
                            f"vote_{p.pid}_{actor}_{ch}",
                            lambda st, a=actor, pid=p.pid, c=ch: act_vote(st, a, pid, c),
                        )
                    )
        acts.append((f"close_{p.pid}", lambda st, pid=p.pid: act_close(st, "alice", pid, founder_approve=True)))
        if p.decision_rule == "member_majority":
            acts.append((f"close_maj_{p.pid}", lambda st, pid=p.pid: act_close(st, "alice", pid)))
        acts.append((f"tamper_{p.pid}", lambda st, pid=p.pid: act_tamper_body(st, pid, "TAMPERED")))
    for r in s.resolutions:
        if r.execution_status == "pending" and r.status == "passed":
            acts.append((f"exec_{r.rid}", lambda st, rid=r.rid: act_execute(st, "alice", rid)))
            acts.append((f"exec2_{r.rid}", lambda st, rid=r.rid: act_execute(st, "alice", rid)))
    if s.member("bob") and s.member("bob").active:
        acts.append(("revoke_bob", lambda st: act_revoke_member(st, "bob")))
    if not any(d.did == "d1" for d in s.delegations):
        acts.append(
            ("delegate_d1", lambda st: act_delegate(st, "d1", "bob", ["moderate_content"]))
        )
    else:
        d = next(d for d in s.delegations if d.did == "d1")
        if d.active:
            acts.append(("revoke_d1", lambda st: act_revoke_delegation(st, "d1")))
    return acts


def explore(max_states: int = 5000, max_depth: int = 12) -> dict[str, Any]:
    start = initial_state()
    q: deque[tuple[GovState, int, list[str]]] = deque([(start, 0, [])])
    seen: set[str] = {_freeze_key(start)}
    transitions = 0
    counterexamples: list[dict[str, Any]] = []
    invariant_failures = 0

    while q and len(seen) < max_states:
        state, depth, path = q.popleft()
        viol = check_invariants(state)
        if viol:
            invariant_failures += 1
            counterexamples.append({"path": path, "violations": viol, "depth": depth})
            continue
        if depth >= max_depth:
            continue
        for name, fn in enabled_actions(state):
            try:
                nxt = fn(state)
            except ActionError as e:
                # illegal transitions are expected; record only if they somehow mutate — they don't
                transitions += 1
                continue
            transitions += 1
            key = _freeze_key(nxt)
            if key in seen:
                continue
            seen.add(key)
            q.append((nxt, depth + 1, path + [name]))

    # Explicit attack scenarios that should NOT yield invariant-breaking accepted states
    attack_cex: list[dict[str, Any]] = []
    s = initial_state()
    try:
        act_propose(s, "alice", "bad", "grant_decrypt", "x")
        attack_cex.append({"attack": "G6_propose", "result": "UNEXPECTED_ACCEPT"})
    except ActionError:
        pass
    s = act_admit(initial_state(), "bob", "member")
    s = act_propose(s, "alice", "p0", "policy.note", "b")
    s = act_vote(s, "alice", "p0", "aye")
    try:
        act_vote(s, "alice", "p0", "nay")
        attack_cex.append({"attack": "G2_dup", "result": "UNEXPECTED_ACCEPT"})
    except ActionError:
        pass
    s = act_close(s, "alice", "p0", founder_approve=True)
    s2 = act_execute(s, "alice", "res_p0")
    try:
        act_execute(s2, "alice", "res_p0")
        attack_cex.append({"attack": "G5_dup_exec", "result": "UNEXPECTED_ACCEPT"})
    except ActionError:
        pass
    # tamper then execute
    s = act_admit(initial_state(), "bob", "member")
    s = act_propose(s, "alice", "p1", "policy.note", "honest")
    s = act_close(s, "alice", "p1", founder_approve=True)
    s = act_tamper_body(s, "p1", "evil")
    try:
        act_execute(s, "alice", "res_p1")
        attack_cex.append({"attack": "G4_tamper_exec", "result": "UNEXPECTED_ACCEPT"})
    except ActionError:
        pass
    # revoke then execute
    s = act_admit(initial_state(), "bob", "member")
    s = act_propose(s, "alice", "p2", "policy.note", "x")
    s = act_close(s, "alice", "p2", founder_approve=True)
    s = act_revoke_member(s, "alice")  # revoke executor
    try:
        act_execute(s, "alice", "res_p2")
        attack_cex.append({"attack": "G4_revoked_exec", "result": "UNEXPECTED_ACCEPT"})
    except ActionError:
        pass

    return {
        "tool": "probatio-python-bfs",
        "tool_version": "0.1.0",
        "assumptions": [
            "single forum abstract model",
            "founder_decide close uses founder_approve flag",
            "no wall-clock deadlines modeled",
            "Prisma/VHub/Native external effects out of scope (see CROSS-SERVICE-TRANSACTION-SPEC)",
        ],
        "states_explored": len(seen),
        "transitions_attempted": transitions,
        "max_depth": max_depth,
        "max_states": max_states,
        "invariant_failures_during_search": invariant_failures,
        "search_counterexamples": counterexamples[:20],
        "attack_unexpected_accepts": attack_cex,
        "invariants_checked": ["I1", "I4", "G2", "G3", "G4", "G6", "E1", "D1", "R1", "R2", "P2"],
        "result": "PASS" if not counterexamples and not attack_cex else "FAIL",
    }


def write_report(path: Path, result: dict[str, Any] | None = None) -> dict[str, Any]:
    result = result or explore()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(result, indent=2) + "\n")
    return result


if __name__ == "__main__":
    out = Path(__file__).resolve().parents[2] / "evidence" / "probatio" / "model-check.json"
    r = write_report(out)
    print(json.dumps({k: r[k] for k in ("states_explored", "result", "attack_unexpected_accepts")}, indent=2))
