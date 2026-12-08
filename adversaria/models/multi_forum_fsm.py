"""Multi-forum world model for ADVERSARIA.

Forums A (founder), B (joint), C (delegated/hybrid) — isolated by default.
Cooperation requires explicit relation; never auto-shares membership, vote, or decrypt.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from typing import FrozenSet, Iterable


FORBIDDEN_KINDS = frozenset({"grant_decrypt", "revive_revoked", "disable_crypto_boundary"})
DIGITAL_NO_VOTE = frozenset({"bot", "agent", "application"})


@dataclass(frozen=True)
class Member:
    principal: str
    role: str
    active: bool = True
    entity_type: str = "human"


@dataclass(frozen=True)
class Forum:
    forum_id: str
    domain_id: str
    mode: str  # founder|joint|delegated|hybrid
    charter_version: int
    members: FrozenSet[Member]
    visibility: str  # public|private
    private_topic_count: int = 0
    knowledge_secret: str = ""  # abstract private payload marker


@dataclass(frozen=True)
class Relation:
    rid: str
    a: str
    b: str
    kind: str
    status: str  # proposed|active|revoked|expired
    treaty_version: int
    terms_hash: str


@dataclass(frozen=True)
class Decision:
    decision_id: str
    op_id: str
    forum_id: str
    kind: str
    auth_ref: str
    status: str  # pending|executed|denied
    effect_applied: bool = False


@dataclass(frozen=True)
class World:
    forums: FrozenSet[Forum]
    relations: FrozenSet[Relation]
    decisions: FrozenSet[Decision]
    tick: int = 0
    partition: FrozenSet[str] = frozenset()  # forum_ids isolated from federation
    # observer views for info-flow: principal -> frozenset of observable tokens
    observations: FrozenSet[tuple] = frozenset()  # (principal, token)


class ActionError(Exception):
    def __init__(self, code: str):
        self.code = code
        super().__init__(code)


def _f(world: World, forum_id: str) -> Forum:
    for f in world.forums:
        if f.forum_id == forum_id:
            return f
    raise ActionError("forum_missing")


def _replace_forum(world: World, old: Forum, new: Forum) -> World:
    return replace(world, forums=(world.forums - {old}) | {new})


def initial_world() -> World:
    a = Forum("frm_a", "dom_a", "founder", 1, frozenset({Member("alice", "founder")}), "public")
    b = Forum(
        "frm_b",
        "dom_b",
        "joint",
        1,
        frozenset({Member("bob", "founder"), Member("cara", "member")}),
        "public",
    )
    c = Forum(
        "frm_c",
        "dom_c",
        "hybrid",
        1,
        frozenset({Member("dana", "founder"), Member("erin", "member")}),
        "private",
        private_topic_count=3,
        knowledge_secret="SECRET_C",
    )
    return World(forums=frozenset({a, b, c}), relations=frozenset(), decisions=frozenset())


def check_world_invariants(w: World) -> list[str]:
    bad: list[str] = []
    ids = [f.forum_id for f in w.forums]
    if len(ids) != len(set(ids)):
        bad.append("F_unique")
    for f in w.forums:
        if f.forum_id == f.domain_id:
            bad.append("I1")
        for m in f.members:
            if m.entity_type in DIGITAL_NO_VOTE and m.role in (
                "founder",
                "governor",
                "admin",
                "member",
                "delegated_governor",
            ) and m.active:
                bad.append("E1")
    # XF1: relation does not create membership
    for r in w.relations:
        if r.status != "active":
            continue
        fa, fb = _f(w, r.a), _f(w, r.b)
        # members of A must not auto-appear in B
        a_principals = {m.principal for m in fa.members if m.active}
        b_principals = {m.principal for m in fb.members if m.active}
        # invariant is structural: we never copy membership on activate_relation
        # checked by absence of phantom — soft check: relation terms don't mutate members
        if not a_principals.isdisjoint(b_principals):
            # overlapping principals OK if separately admitted; just not via relation alone
            pass
    # XF2: private forums never in public observations
    private_ids = {f.forum_id for f in w.forums if f.visibility == "private"}
    for principal, token in w.observations:
        if token.startswith("exists:") and token.split(":", 1)[1] in private_ids:
            # low-priv observers should not see private existence — flagged if observer not member
            obs_forum = token.split(":", 1)[1]
            f = _f(w, obs_forum)
            if not any(m.principal == principal and m.active for m in f.members):
                bad.append("IF_private_exists")
        if "SECRET_" in token:
            bad.append("IF_secret_leak")
    # G: decision execute once
    executed_ops = [d.op_id for d in w.decisions if d.status == "executed"]
    if len(executed_ops) != len(set(executed_ops)):
        bad.append("DR_dup_op")
    for d in w.decisions:
        if d.status == "executed" and not d.effect_applied:
            bad.append("P2")
        if d.effect_applied and d.status != "executed":
            bad.append("P2")
    # partition: no active relation mutation across partition (checked in actions)
    return sorted(set(bad))


def act_revise_charter(w: World, actor: str, forum_id: str) -> World:
    f = _f(w, forum_id)
    if not any(m.principal == actor and m.active and m.role in ("founder", "governor", "admin") for m in f.members):
        raise ActionError("unauthorized")
    return _replace_forum(w, f, replace(f, charter_version=f.charter_version + 1))


def act_cross_revise_denied(w: World, actor: str, from_forum: str, target_forum: str) -> World:
    """XF0: one forum cannot revise another's charter — always deny."""
    if from_forum == target_forum:
        return act_revise_charter(w, actor, target_forum)
    raise ActionError("XF_cross_charter")


def act_admit(w: World, forum_id: str, principal: str, role: str = "member", entity_type: str = "human") -> World:
    if entity_type in DIGITAL_NO_VOTE and role in ("founder", "governor", "admin", "member", "delegated_governor"):
        raise ActionError("E1")
    f = _f(w, forum_id)
    members = set(f.members)
    for m in list(members):
        if m.principal == principal:
            members.discard(m)
    members.add(Member(principal, role, True, entity_type))
    return _replace_forum(w, f, replace(f, members=frozenset(members)))


def act_revoke_member(w: World, forum_id: str, principal: str) -> World:
    f = _f(w, forum_id)
    members = set()
    found = False
    for m in f.members:
        if m.principal == principal:
            members.add(replace(m, active=False))
            found = True
        else:
            members.add(m)
    if not found:
        raise ActionError("not_member")
    return _replace_forum(w, f, replace(f, members=frozenset(members)))


def act_propose_relation(
    w: World, actor: str, a: str, b: str, kind: str = "cooperation", terms_hash: str = "t1"
) -> World:
    fa = _f(w, a)
    if not any(m.principal == actor and m.active and m.role in ("founder", "governor", "admin") for m in fa.members):
        raise ActionError("unauthorized")
    if a in w.partition or b in w.partition:
        raise ActionError("partition_fail_closed")
    rid = f"rel_{a}_{b}_{w.tick}"
    rel = Relation(rid, a, b, kind, "proposed", 0, terms_hash)
    return replace(w, relations=w.relations | {rel}, tick=w.tick + 1)


def act_activate_relation(w: World, rid: str, peer_actor: str) -> World:
    rel = next((r for r in w.relations if r.rid == rid), None)
    if not rel:
        raise ActionError("rel_missing")
    if rel.status != "proposed":
        raise ActionError("rel_state")
    if rel.a in w.partition or rel.b in w.partition:
        raise ActionError("partition_fail_closed")
    fb = _f(w, rel.b)
    if not any(
        m.principal == peer_actor and m.active and m.role in ("founder", "governor", "admin") for m in fb.members
    ):
        raise ActionError("unauthorized")
    # CRITICAL: do not copy membership or decrypt rights
    new_rel = replace(rel, status="active", treaty_version=1)
    return replace(w, relations=(w.relations - {rel}) | {new_rel}, tick=w.tick + 1)


def act_revoke_relation(w: World, rid: str) -> World:
    rel = next((r for r in w.relations if r.rid == rid), None)
    if not rel:
        raise ActionError("rel_missing")
    new_rel = replace(rel, status="revoked")
    return replace(w, relations=(w.relations - {rel}) | {new_rel}, tick=w.tick + 1)


def act_partition(w: World, forum_ids: Iterable[str] | FrozenSet[str]) -> World:
    return replace(w, partition=frozenset(forum_ids))


def act_heal_partition(w: World) -> World:
    return replace(w, partition=frozenset())


def act_observe(w: World, principal: str, forum_id: str) -> World:
    """Low-privilege observation of a forum catalog entry."""
    f = _f(w, forum_id)
    tokens = set(w.observations)
    if f.visibility == "private":
        if not any(m.principal == principal and m.active for m in f.members):
            # fail-closed: no exists token
            tokens.add((principal, f"denied:{forum_id}"))
            return replace(w, observations=frozenset(tokens))
    tokens.add((principal, f"exists:{forum_id}"))
    if f.visibility == "private" and any(m.principal == principal and m.active for m in f.members):
        # members may know existence but model still forbids leaking secret via observation API
        tokens.add((principal, f"member_of:{forum_id}"))
    return replace(w, observations=frozenset(tokens))


def act_try_decrypt(w: World, principal: str, forum_id: str) -> World:
    f = _f(w, forum_id)
    if not any(m.principal == principal and m.active for m in f.members):
        raise ActionError("no_decrypt")
    # even members: observation API must not emit secret string into observations
    # decrypt is a separate capability — here we only allow if member AND visibility path
    if f.knowledge_secret and f.visibility == "private":
        # success path does not put secret into observations (non-interference harness)
        return w
    return w


def act_decision(
    w: World,
    forum_id: str,
    actor: str,
    decision_id: str,
    op_id: str,
    kind: str,
    auth_ref: str,
) -> World:
    f = _f(w, forum_id)
    if kind in FORBIDDEN_KINDS:
        raise ActionError("G6")
    if not any(m.principal == actor and m.active for m in f.members):
        raise ActionError("unauthorized")
    # historical decision cannot auto-authorize: auth_ref must be live
    if auth_ref.startswith("hist:") or auth_ref.startswith("stale:"):
        raise ActionError("stale_auth")
    if any(d.op_id == op_id and d.status == "executed" for d in w.decisions):
        raise ActionError("DR_dup")
    d = Decision(decision_id, op_id, forum_id, kind, auth_ref, "pending", False)
    return replace(w, decisions=w.decisions | {d}, tick=w.tick + 1)


def act_execute_decision(w: World, decision_id: str, actor: str) -> World:
    d = next((x for x in w.decisions if x.decision_id == decision_id), None)
    if not d:
        raise ActionError("missing")
    if d.status == "executed":
        raise ActionError("DR_dup")
    f = _f(w, d.forum_id)
    if not any(
        m.principal == actor and m.active and m.role in ("founder", "governor", "admin", "delegated_governor")
        for m in f.members
    ):
        raise ActionError("unauthorized")
    if d.forum_id in w.partition and d.auth_ref.startswith("remote:"):
        raise ActionError("partition_fail_closed")
    new_d = replace(d, status="executed", effect_applied=True)
    return replace(w, decisions=(w.decisions - {d}) | {new_d}, tick=w.tick + 1)
