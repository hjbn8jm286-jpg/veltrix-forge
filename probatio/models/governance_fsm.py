"""Executable FORGE governance finite-state model (PROBATIO).

Maps to ConstitutioService semantics under documented assumptions.
This is a verification artifact — not a second product runtime.
"""
from __future__ import annotations

import hashlib
import math
from dataclasses import dataclass, field, replace
from typing import Any, FrozenSet, Iterable


FORBIDDEN_KINDS = frozenset({"grant_decrypt", "revive_revoked", "disable_crypto_boundary"})
VOTING_ROLES = frozenset({"founder", "governor", "admin", "member", "delegated_governor"})
DIGITAL_NO_VOTE = frozenset({"bot", "agent", "application"})


def _h(s: str) -> str:
    return hashlib.sha256(s.encode()).hexdigest()


@dataclass(frozen=True)
class Member:
    principal: str
    role: str
    active: bool = True
    entity_type: str = "human"


@dataclass(frozen=True)
class Proposal:
    pid: str
    kind: str
    body: str
    body_hash: str
    charter_version: int
    snapshot: FrozenSet[str]
    quorum: float
    pass_ratio: float
    status: str  # open|passed|rejected
    decision_rule: str
    votes: frozenset  # frozenset of (principal, choice) active votes


@dataclass(frozen=True)
class Resolution:
    rid: str
    proposal_id: str
    charter_version: int
    status: str  # passed|rejected
    execution_status: str  # pending|executed|not_applicable
    effect_applied: bool = False


@dataclass(frozen=True)
class Delegation:
    did: str
    grantee: str
    scopes: FrozenSet[str]
    active: bool


@dataclass(frozen=True)
class GovState:
    forum_id: str
    domain_id: str
    charter_version: int
    governance_mode: str
    members: frozenset  # frozenset[Member]
    proposals: frozenset  # frozenset[Proposal]
    resolutions: frozenset  # frozenset[Resolution]
    delegations: frozenset  # frozenset[Delegation]
    content_keys: frozenset  # forum_ids that have decrypt material for actor set — abstract
    private_forums: frozenset
    public_catalog: frozenset
    runs_used: int = 0
    run_limit: int = 50
    live_market: int = 0

    def member(self, principal: str) -> Member | None:
        for m in self.members:
            if m.principal == principal:
                return m
        return None


class ActionError(Exception):
    def __init__(self, code: str):
        self.code = code
        super().__init__(code)


def initial_state(
    *,
    forum_id: str = "frm_a",
    domain_id: str = "dom_a",
    founder: str = "alice",
) -> GovState:
    assert forum_id != domain_id
    return GovState(
        forum_id=forum_id,
        domain_id=domain_id,
        charter_version=1,
        governance_mode="founder",
        members=frozenset({Member(founder, "founder", True, "human")}),
        proposals=frozenset(),
        resolutions=frozenset(),
        delegations=frozenset(),
        content_keys=frozenset({forum_id}),
        private_forums=frozenset(),
        public_catalog=frozenset({forum_id}),
    )


def check_invariants(s: GovState) -> list[str]:
    """Return list of violated invariant ids (empty ⇒ holds)."""
    bad: list[str] = []
    # I1
    if s.forum_id == s.domain_id:
        bad.append("I1")
    # I4
    if s.public_catalog & s.private_forums:
        bad.append("I4")
    # G2 / G3
    for p in s.proposals:
        principals = [v[0] for v in p.votes]
        if len(principals) != len(set(principals)):
            bad.append("G2")
        if p.kind in FORBIDDEN_KINDS and p.status == "open":
            bad.append("G6")
    # one resolution per proposal
    props_with_res = [r.proposal_id for r in s.resolutions]
    if len(props_with_res) != len(set(props_with_res)):
        bad.append("G3")
    for r in s.resolutions:
        # P2 / G4–G5 abstract: executed iff effect_applied for passed/pending path
        if r.status == "passed":
            if r.execution_status == "executed" and not r.effect_applied:
                bad.append("P2")
            if r.execution_status == "pending" and r.effect_applied:
                bad.append("P2")
        if r.execution_status == "executed" and r.status != "passed":
            bad.append("G4")
    # E1
    for m in s.members:
        if m.entity_type in DIGITAL_NO_VOTE and m.role in VOTING_ROLES and m.active:
            bad.append("E1")
    # R1 R2
    if s.runs_used > s.run_limit:
        bad.append("R1")
    if s.live_market != 0:
        bad.append("R2")
    # D1
    for d in s.delegations:
        if "read_private_content" in d.scopes or "export_content_key" in d.scopes:
            bad.append("D1")
    return sorted(set(bad))


def _replace_proposal(s: GovState, old: Proposal, new: Proposal) -> GovState:
    return replace(s, proposals=(s.proposals - {old}) | {new})


def _replace_resolution(s: GovState, old: Resolution, new: Resolution) -> GovState:
    return replace(s, resolutions=(s.resolutions - {old}) | {new})


def act_admit(s: GovState, principal: str, role: str, entity_type: str = "human") -> GovState:
    if entity_type in DIGITAL_NO_VOTE and role in VOTING_ROLES:
        raise ActionError("E1")
    existing = s.member(principal)
    members = set(s.members)
    if existing:
        members.discard(existing)
    members.add(Member(principal, role, True, entity_type))
    return replace(s, members=frozenset(members))


def act_revoke_member(s: GovState, principal: str) -> GovState:
    m = s.member(principal)
    if not m:
        raise ActionError("not_member")
    members = (s.members - {m}) | {replace(m, active=False)}
    return replace(s, members=frozenset(members))


def act_propose(
    s: GovState,
    actor: str,
    pid: str,
    kind: str,
    body: str,
    *,
    decision_rule: str = "member_majority",
    quorum: float = 0.5,
    pass_ratio: float = 0.5,
) -> GovState:
    if kind in FORBIDDEN_KINDS:
        raise ActionError("G6")
    m = s.member(actor)
    if not m or not m.active:
        raise ActionError("G1")
    snapshot = frozenset(x.principal for x in s.members if x.active and x.role in VOTING_ROLES)
    if not snapshot and decision_rule == "member_majority":
        raise ActionError("no_voters")
    p = Proposal(
        pid=pid,
        kind=kind,
        body=body,
        body_hash=_h(body),
        charter_version=s.charter_version,
        snapshot=snapshot,
        quorum=quorum,
        pass_ratio=pass_ratio,
        status="open",
        decision_rule=decision_rule,
        votes=frozenset(),
    )
    return replace(s, proposals=s.proposals | {p})


def act_vote(s: GovState, actor: str, pid: str, choice: str) -> GovState:
    prop = next((p for p in s.proposals if p.pid == pid), None)
    if not prop or prop.status != "open":
        raise ActionError("G1")
    if actor not in prop.snapshot:
        raise ActionError("G1")
    m = s.member(actor)
    if not m or not m.active or m.role not in VOTING_ROLES:
        raise ActionError("G1")
    if any(v[0] == actor for v in prop.votes):
        raise ActionError("G2")
    new_votes = prop.votes | {(actor, choice)}
    return _replace_proposal(s, prop, replace(prop, votes=new_votes))


def _tally(prop: Proposal) -> dict[str, Any]:
    aye = sum(1 for _, c in prop.votes if c == "aye")
    nay = sum(1 for _, c in prop.votes if c == "nay")
    abstain = sum(1 for _, c in prop.votes if c == "abstain")
    eligible = len(prop.snapshot)
    cast = aye + nay + abstain
    need = int(math.ceil(eligible * prop.quorum - 1e-12)) if eligible else 0
    quorum_met = cast >= need and eligible > 0
    decisive = aye + nay
    ratio_ok = (aye / decisive) >= prop.pass_ratio if decisive else False
    return {"passed": quorum_met and ratio_ok, "aye": aye, "nay": nay, "abstain": abstain}


def act_close(s: GovState, actor: str, pid: str, *, founder_approve: bool | None = None) -> GovState:
    prop = next((p for p in s.proposals if p.pid == pid), None)
    if not prop or prop.status != "open":
        raise ActionError("G3")
    # already has resolution?
    if any(r.proposal_id == pid for r in s.resolutions):
        raise ActionError("G3")
    m = s.member(actor)
    if prop.decision_rule == "founder_decide":
        if not m or not m.active or m.role not in ("founder", "governor", "admin"):
            raise ActionError("auth")
        passed = True if founder_approve is None else bool(founder_approve)
    else:
        passed = _tally(prop)["passed"]
    status = "passed" if passed else "rejected"
    new_prop = replace(prop, status=status)
    rid = f"res_{pid}"
    res = Resolution(
        rid=rid,
        proposal_id=pid,
        charter_version=prop.charter_version,
        status=status,
        execution_status="pending" if passed else "not_applicable",
        effect_applied=False,
    )
    return replace(
        s,
        proposals=(s.proposals - {prop}) | {new_prop},
        resolutions=s.resolutions | {res},
    )


def act_execute(s: GovState, actor: str, rid: str) -> GovState:
    res = next((r for r in s.resolutions if r.rid == rid), None)
    if not res:
        raise ActionError("missing")
    if res.status != "passed" or res.execution_status != "pending":
        raise ActionError("G4")
    prop = next((p for p in s.proposals if p.pid == res.proposal_id), None)
    if not prop:
        raise ActionError("missing_prop")
    if _h(prop.body) != prop.body_hash:
        raise ActionError("G4_hash")
    m = s.member(actor)
    if not m or not m.active or m.role not in ("founder", "governor", "admin", "delegated_governor"):
        raise ActionError("G4_auth")
    # charter drift
    if s.charter_version != res.charter_version and prop.kind not in ("revise_charter", "change_governance_mode"):
        raise ActionError("G4_drift")
    new_s = s
    if prop.kind == "revise_charter":
        new_s = replace(new_s, charter_version=s.charter_version + 1)
    if prop.kind == "change_governance_mode":
        # body encodes mode after ':'
        mode = prop.body.split(":", 1)[-1]
        new_s = replace(new_s, governance_mode=mode, charter_version=s.charter_version + 1)
    new_res = replace(res, execution_status="executed", effect_applied=True)
    return replace(
        new_s,
        resolutions=(new_s.resolutions - {res}) | {new_res},
    )


def act_tamper_body(s: GovState, pid: str, new_body: str) -> GovState:
    """Adversary action: mutate body without hash (should make execute fail)."""
    prop = next((p for p in s.proposals if p.pid == pid), None)
    if not prop:
        raise ActionError("missing")
    return _replace_proposal(s, prop, replace(prop, body=new_body))


def act_delegate(s: GovState, did: str, grantee: str, scopes: Iterable[str]) -> GovState:
    scopes_f = frozenset(scopes)
    if scopes_f & {"read_private_content", "export_content_key"}:
        raise ActionError("D1")
    d = Delegation(did, grantee, scopes_f, True)
    return replace(s, delegations=s.delegations | {d})


def act_revoke_delegation(s: GovState, did: str) -> GovState:
    d = next((x for x in s.delegations if x.did == did), None)
    if not d:
        raise ActionError("missing")
    return replace(s, delegations=(s.delegations - {d}) | {replace(d, active=False)})
