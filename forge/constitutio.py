"""FORGE Phase 2 CONSTITUTIO — charter, proposals, voting, resolutions, delegation.

Forum governance business layer. Domain-level Foedus proposals remain Foedus authority;
this module never grants decrypt or revives crypto boundaries.
"""
from __future__ import annotations

import hashlib
import json
import math
import sqlite3
from datetime import datetime, timedelta, timezone
from typing import TYPE_CHECKING, Any

from . import (
    DELEGATION_SCOPES,
    FORBIDDEN_PROPOSAL_KINDS,
    GOVERNANCE,
    MEMBER_ROLES,
    PROPOSAL_KINDS,
    VOTE_CHOICES,
    VOTING_ROLES,
)
from .errors import Forbidden, NotFound, ValidationError
from .vault import dumps, key_fingerprint

if TYPE_CHECKING:
    from .engine import ForumEngine


def _utc() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _parse_utc(s: str) -> datetime:
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


DEFAULT_CHARTER_TEMPLATE = {
    "schema": "forge-constitutio/0.2",
    "purpose": "",
    "governance_mode": "founder",
    "membership": "approval",
    "rights_duties": "members may propose within charter; observers may not vote",
    "decision_procedure": "mode-dependent",
    "voting_rules": {
        "quorum": 0.5,
        "pass_ratio": 0.5,
        "eligibility": "snapshot_and_active_voting_role",
        "duplicate_vote": "forbidden",
        "cross_forum_vote": "forbidden",
    },
    "admin_powers": "founder_or_delegated_within_scope",
    "disclosure": "visibility-bound; governance ≠ decrypt",
    "appeals": "content_actions_reviewable",
    "amendment": "revise_charter proposal or founder path per mode",
    "succession": "change_governance_mode proposal",
    "exit_dissolve": "authorized_export_then_seal",
    "crypto_invariants": [
        "votes_cannot_grant_decrypt",
        "governance_not_read_right",
        "forum_id_ne_domain_id",
    ],
}


class ConstitutioService:
    def __init__(self, engine: "ForumEngine"):
        self.eng = engine

    # ----- charter helpers -----
    def default_charter(self, *, purpose: str, governance_mode: str, admission: str, forum_id: str, domain_id: str) -> dict[str, Any]:
        body = json.loads(json.dumps(DEFAULT_CHARTER_TEMPLATE))
        body["purpose"] = purpose
        body["governance_mode"] = governance_mode
        body["membership"] = admission
        body["forum_id"] = forum_id
        body["domain_id"] = domain_id
        return body

    def _charter(self, forum_id: str) -> dict[str, Any]:
        return self.eng.get_charter(forum_id)

    def _mode(self, forum_id: str) -> str:
        return self.eng.get_forum(forum_id)["governance_mode"]

    def _active_voters(self, forum_id: str) -> list[str]:
        rows = self.eng.store.conn().execute(
            "SELECT principal_id, role FROM forum_members WHERE forum_id=? AND status='active'",
            (forum_id,),
        ).fetchall()
        return [r["principal_id"] for r in rows if r["role"] in VOTING_ROLES]

    def _has_scope(self, forum_id: str, principal_id: str, scope: str) -> bool:
        if self.eng._is_forum_member(forum_id, principal_id, roles=("founder", "governor", "admin")):
            return True
        now = _utc()
        row = self.eng.store.conn().execute(
            "SELECT scope, expires_at, status FROM delegations "
            "WHERE forum_id=? AND grantee_id=? AND status='active'",
            (forum_id, principal_id),
        ).fetchone()
        if not row:
            return False
        if row["expires_at"] and row["expires_at"] < now:
            return False
        scopes = json.loads(row["scope"])
        return scope in scopes

    # ----- proposals -----
    def create_proposal(
        self,
        actor,
        forum_id: str,
        *,
        kind: str,
        body: dict[str, Any],
        deadline_hours: int = 72,
        decision_rule: str | None = None,
    ) -> dict[str, Any]:
        forum = self.eng.get_forum(forum_id)
        if forum["status"] != "ACTIVE":
            raise Forbidden("forum not ACTIVE")
        if kind in FORBIDDEN_PROPOSAL_KINDS:
            raise Forbidden("proposal kind forbidden by crypto/governance invariants", kind=kind)
        if kind not in PROPOSAL_KINDS:
            raise ValidationError("unknown proposal kind", kind=kind)
        if not self.eng._is_forum_member(forum_id, actor.principal_id):
            raise Forbidden("not a forum member")

        mode = forum["governance_mode"]
        # Founder mode: only founder/admin may propose governance-changing kinds unless delegated
        gov_kinds = ("revise_charter", "change_governance_mode", "appoint_role", "revoke_role", "dissolve_forum")
        if mode == "founder" and kind in gov_kinds:
            if not self.eng._is_forum_member(forum_id, actor.principal_id, roles=("founder", "admin", "governor")):
                if not self._has_scope(forum_id, actor.principal_id, "propose_governance"):
                    raise Forbidden("founder-mode: unauthorized proposer")
        if mode == "joint" and kind in gov_kinds:
            if actor.principal_id not in self._active_voters(forum_id):
                raise Forbidden("joint-mode: proposer lacks voting role")

        charter = self._charter(forum_id)
        rules = charter.get("voting_rules") or DEFAULT_CHARTER_TEMPLATE["voting_rules"]
        snapshot = self._active_voters(forum_id)
        if not snapshot and kind in gov_kinds:
            raise Forbidden("no eligible voters")

        # Immutable body binding
        body_text = dumps(body)
        body_hash = hashlib.sha256(body_text.encode()).hexdigest()
        from .engine import new_id

        pid = new_id("prop")
        now = _utc()
        deadline = (datetime.now(timezone.utc) + timedelta(hours=deadline_hours)).replace(microsecond=0).isoformat()
        rule = decision_rule or ("founder_decide" if mode == "founder" and kind not in ("change_governance_mode",) else "member_majority")
        # Mode transitions always require member_majority even in founder forums when converting away
        if kind == "change_governance_mode":
            rule = "member_majority"

        conn = self.eng.store.conn()
        conn.execute(
            "INSERT INTO proposals(proposal_id, forum_id, kind, body, body_hash, charter_version, proposer_id, "
            "decision_rule, quorum, pass_ratio, deadline_at, voter_snapshot, status, created_at) "
            "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                pid,
                forum_id,
                kind,
                body_text,
                body_hash,
                int(forum["charter_version"]),
                actor.principal_id,
                rule,
                float(rules.get("quorum", 0.5)),
                float(rules.get("pass_ratio", 0.5)),
                deadline,
                json.dumps(snapshot),
                "open",
                now,
            ),
        )
        self.eng._audit(forum_id, "proposal.created", actor.principal_id, {"proposal_id": pid, "kind": kind})
        self._notify(forum_id, "vmail", "governance.proposal", {"proposal_id": pid, "kind": kind})
        conn.commit()
        return {
            "proposal_id": pid,
            "status": "open",
            "body_hash": body_hash,
            "charter_version": int(forum["charter_version"]),
            "decision_rule": rule,
            "voter_snapshot": snapshot,
            "deadline_at": deadline,
        }

    def cast_vote(self, actor, proposal_id: str, *, choice: str) -> dict[str, Any]:
        if choice not in VOTE_CHOICES:
            raise ValidationError("invalid vote choice")
        prop = self._get_proposal(proposal_id)
        if prop["status"] != "open":
            raise Forbidden("proposal not open")
        if _utc() > prop["deadline_at"]:
            raise Forbidden("proposal voting expired")
        snapshot = json.loads(prop["voter_snapshot"])
        if actor.principal_id not in snapshot:
            raise Forbidden("not in voter snapshot")
        # Must still be active voting member of THIS forum only
        if not self.eng._is_forum_member(prop["forum_id"], actor.principal_id):
            raise Forbidden("membership inactive")
        role_row = self.eng.store.conn().execute(
            "SELECT role FROM forum_members WHERE forum_id=? AND principal_id=? AND status='active'",
            (prop["forum_id"], actor.principal_id),
        ).fetchone()
        if not role_row or role_row["role"] not in VOTING_ROLES:
            raise Forbidden("role cannot vote")

        existing = self.eng.store.conn().execute(
            "SELECT vote_id, withdrawn_at FROM votes WHERE proposal_id=? AND principal_id=?",
            (proposal_id, actor.principal_id),
        ).fetchone()
        if existing and not existing["withdrawn_at"]:
            raise Forbidden("duplicate vote forbidden")

        from .engine import new_id

        vid = new_id("vote")
        now = _utc()
        if existing and existing["withdrawn_at"]:
            self.eng.store.conn().execute(
                "UPDATE votes SET choice=?, created_at=?, withdrawn_at=NULL WHERE vote_id=?",
                (choice, now, existing["vote_id"]),
            )
            vid = existing["vote_id"]
        else:
            self.eng.store.conn().execute(
                "INSERT INTO votes(vote_id, proposal_id, principal_id, choice, created_at) VALUES(?,?,?,?,?)",
                (vid, proposal_id, actor.principal_id, choice, now),
            )
        self.eng._audit(prop["forum_id"], "vote.cast", actor.principal_id, {"proposal_id": proposal_id, "choice": choice})
        self.eng.store.conn().commit()
        return {"vote_id": vid, "proposal_id": proposal_id, "choice": choice}

    def withdraw_vote(self, actor, proposal_id: str) -> dict[str, Any]:
        prop = self._get_proposal(proposal_id)
        if prop["status"] != "open":
            raise Forbidden("proposal not open")
        row = self.eng.store.conn().execute(
            "SELECT * FROM votes WHERE proposal_id=? AND principal_id=? AND withdrawn_at IS NULL",
            (proposal_id, actor.principal_id),
        ).fetchone()
        if not row:
            raise NotFound("active vote not found")
        now = _utc()
        self.eng.store.conn().execute(
            "UPDATE votes SET withdrawn_at=? WHERE vote_id=?", (now, row["vote_id"])
        )
        self.eng.store.conn().commit()
        return {"vote_id": row["vote_id"], "withdrawn": True}

    def _get_proposal(self, proposal_id: str) -> dict[str, Any]:
        row = self.eng.store.conn().execute(
            "SELECT * FROM proposals WHERE proposal_id=?", (proposal_id,)
        ).fetchone()
        if not row:
            raise NotFound("proposal not found")
        return dict(row)

    def tally(self, proposal_id: str) -> dict[str, Any]:
        prop = self._get_proposal(proposal_id)
        snapshot = json.loads(prop["voter_snapshot"])
        votes = self.eng.store.conn().execute(
            "SELECT principal_id, choice FROM votes WHERE proposal_id=? AND withdrawn_at IS NULL",
            (proposal_id,),
        ).fetchall()
        # Only count votes from principals still in snapshot (immutable) — already enforced at cast
        aye = nay = abstain = 0
        voters = set()
        for v in votes:
            if v["principal_id"] not in snapshot:
                continue
            voters.add(v["principal_id"])
            if v["choice"] == "aye":
                aye += 1
            elif v["choice"] == "nay":
                nay += 1
            else:
                abstain += 1
        eligible = len(snapshot)
        cast = aye + nay + abstain
        # Formal ceil(eligible * quorum); abstain counts toward quorum, not pass_ratio
        quorum_needed = int(math.ceil(eligible * float(prop["quorum"]) - 1e-12)) if eligible else 0
        quorum_met = cast >= quorum_needed and eligible > 0
        decisive = aye + nay
        pass_ratio = float(prop["pass_ratio"])
        ratio_ok = (aye / decisive) >= pass_ratio if decisive else False
        return {
            "eligible": eligible,
            "cast": cast,
            "aye": aye,
            "nay": nay,
            "abstain": abstain,
            "quorum_needed": quorum_needed,
            "quorum_met": quorum_met,
            "pass_ratio_required": pass_ratio,
            "ratio_ok": ratio_ok,
            "passed": bool(quorum_met and ratio_ok),
        }

    def close_and_resolve(self, actor, proposal_id: str, *, force_founder_decide: bool | None = None) -> dict[str, Any]:
        """Close under BEGIN IMMEDIATE — concurrent closers cannot double-insert resolutions."""
        conn = self.eng.store.conn()
        conn.execute("BEGIN IMMEDIATE")
        try:
            prop = self._get_proposal(proposal_id)
            if prop["status"] != "open":
                raise Forbidden("proposal not open")
            forum_id = prop["forum_id"]
            rule = prop["decision_rule"]
            now = _utc()

            if rule == "founder_decide":
                if not self.eng._is_forum_member(forum_id, actor.principal_id, roles=("founder", "governor", "admin")):
                    raise Forbidden("founder_decide requires founder/admin")
                # Explicit None defaults to approve for founder path (documented); callers should pass True/False
                approve = True if force_founder_decide is None else bool(force_founder_decide)
                tally = {
                    "mode": "founder_decide",
                    "decider": actor.principal_id,
                    "approve": approve,
                    "passed": approve,
                    "eligible": 1,
                    "cast": 1,
                    "aye": 1 if approve else 0,
                    "nay": 0 if approve else 1,
                    "abstain": 0,
                    "quorum_met": True,
                    "ratio_ok": True,
                }
            else:
                tally = self.tally(proposal_id)
                approve = tally["passed"]

            status = "passed" if approve else "rejected"
            cur = conn.execute(
                "UPDATE proposals SET status=?, closed_at=? WHERE proposal_id=? AND status='open'",
                (status, now, proposal_id),
            )
            if cur.rowcount != 1:
                raise Forbidden("proposal not open — concurrent close won")
            from .engine import new_id

            rid = new_id("res")
            try:
                conn.execute(
                    "INSERT INTO resolutions(resolution_id, proposal_id, forum_id, charter_version, tally, status, "
                    "execution_status, created_at) VALUES(?,?,?,?,?,?,?,?)",
                    (
                        rid,
                        proposal_id,
                        forum_id,
                        int(prop["charter_version"]),
                        json.dumps(tally),
                        status,
                        "pending" if status == "passed" else "not_applicable",
                        now,
                    ),
                )
            except sqlite3.IntegrityError as e:
                raise Forbidden("resolution already exists for proposal") from e
            self.eng._audit(forum_id, "proposal.closed", actor.principal_id, {"proposal_id": proposal_id, "status": status})
            self._notify(forum_id, "vmail", "governance.resolution", {"proposal_id": proposal_id, "resolution_id": rid, "status": status})
            conn.commit()
            return {"resolution_id": rid, "proposal_id": proposal_id, "status": status, "tally": tally}
        except Exception:
            conn.rollback()
            raise

    def execute_resolution(self, actor, resolution_id: str) -> dict[str, Any]:
        """Atomic execution: verify auth + charter version; idempotent; no silent PASS."""
        conn = self.eng.store.conn()
        conn.execute("BEGIN IMMEDIATE")
        try:
            row = conn.execute(
                "SELECT * FROM resolutions WHERE resolution_id=?", (resolution_id,)
            ).fetchone()
            if not row:
                raise NotFound("resolution not found")
            if row["status"] != "passed":
                raise Forbidden("resolution not passed — cannot execute")
            if row["execution_status"] == "executed":
                raise Forbidden("resolution already executed — duplicate forbidden")
            prop = self._get_proposal(row["proposal_id"])
            forum = self.eng.get_forum(row["forum_id"])
            if int(forum["charter_version"]) != int(row["charter_version"]) and prop["kind"] != "revise_charter":
                # Charter moved under us — require reconfirm except when THIS resolution revises charter
                if prop["kind"] not in ("revise_charter", "change_governance_mode"):
                    raise Forbidden("charter version drift — reconfirm required")

            # Executor must still hold governance authority
            if not self.eng._is_forum_member(
                row["forum_id"], actor.principal_id, roles=("founder", "governor", "admin", "delegated_governor")
            ):
                raise Forbidden("executor unauthorized")

            body = json.loads(prop["body"])
            # Verify body not tampered
            if hashlib.sha256(prop["body"].encode()).hexdigest() != prop["body_hash"]:
                raise Forbidden("proposal body hash mismatch")

            evidence = self._apply_effect(actor, row["forum_id"], prop["kind"], body)
            now = _utc()
            cur = conn.execute(
                "UPDATE resolutions SET execution_status='executed', execution_evidence=?, executed_at=? "
                "WHERE resolution_id=? AND execution_status='pending'",
                (json.dumps(evidence), now, resolution_id),
            )
            if cur.rowcount != 1:
                raise Forbidden("resolution already executed — concurrent execute won")
            self.eng._audit(
                row["forum_id"],
                "resolution.executed",
                actor.principal_id,
                {"resolution_id": resolution_id, "evidence": evidence},
            )
            conn.commit()
            return {
                "resolution_id": resolution_id,
                "execution_status": "executed",
                "evidence": evidence,
                "executed_at": now,
            }
        except Exception:
            conn.rollback()
            raise

    def _apply_effect(self, actor, forum_id: str, kind: str, body: dict[str, Any]) -> dict[str, Any]:
        if kind == "policy.note":
            return {"applied": "policy.note", "text": body.get("text", "")}
        if kind == "appoint_role":
            pid = body["principal_id"]
            role = body["role"]
            if role not in MEMBER_ROLES:
                raise ValidationError("invalid role")
            if role == "founder":
                raise Forbidden("cannot appoint founder via proposal")
            # Ensure member exists
            if not self.eng._is_forum_member(forum_id, pid):
                raise Forbidden("target not a member")
            self.eng.store.conn().execute(
                "UPDATE forum_members SET role=? WHERE forum_id=? AND principal_id=? AND status='active'",
                (role, forum_id, pid),
            )
            return {"applied": "appoint_role", "principal_id": pid, "role": role}
        if kind == "revoke_role":
            pid = body["principal_id"]
            self.eng.store.conn().execute(
                "UPDATE forum_members SET role='member' WHERE forum_id=? AND principal_id=? AND status='active' AND role!='founder'",
                (forum_id, pid),
            )
            return {"applied": "revoke_role", "principal_id": pid}
        if kind == "revise_charter":
            # Use engine publish path logic inline to stay in same transaction
            forum = self.eng.get_forum(forum_id)
            version = int(forum["charter_version"]) + 1
            now = _utc()
            merged = {
                **body.get("charter", body),
                "forum_id": forum_id,
                "domain_id": forum["domain_id"],
                "schema": "forge-constitutio/0.2",
            }
            sig = key_fingerprint((dumps(merged) + actor.principal_id + str(version)).encode())
            self.eng.store.conn().execute(
                "INSERT INTO forum_charters(forum_id, version, body, signature, authored_by, created_at) "
                "VALUES(?,?,?,?,?,?)",
                (forum_id, version, self.eng.store.dumps(merged), sig, actor.principal_id, now),
            )
            self.eng.store.conn().execute(
                "UPDATE forums SET charter_version=?, updated_at=? WHERE forum_id=?",
                (version, now, forum_id),
            )
            return {"applied": "revise_charter", "version": version, "signature": sig}
        if kind == "change_governance_mode":
            new_mode = body["governance_mode"]
            if new_mode not in GOVERNANCE:
                raise ValidationError("invalid governance_mode")
            now = _utc()
            old = self.eng.get_forum(forum_id)["governance_mode"]
            self.eng.store.conn().execute(
                "UPDATE forums SET governance_mode=?, updated_at=? WHERE forum_id=?",
                (new_mode, now, forum_id),
            )
            # Also stamp charter governance_mode
            ch = self._charter(forum_id)
            ch["governance_mode"] = new_mode
            version = int(self.eng.get_forum(forum_id)["charter_version"]) + 1
            sig = key_fingerprint((dumps(ch) + actor.principal_id + str(version)).encode())
            self.eng.store.conn().execute(
                "INSERT INTO forum_charters(forum_id, version, body, signature, authored_by, created_at) "
                "VALUES(?,?,?,?,?,?)",
                (forum_id, version, self.eng.store.dumps(ch), sig, actor.principal_id, now),
            )
            self.eng.store.conn().execute(
                "UPDATE forums SET charter_version=? WHERE forum_id=?",
                (version, forum_id),
            )
            return {"applied": "change_governance_mode", "from": old, "to": new_mode, "charter_version": version}
        if kind == "board_adjust":
            name = body.get("name", "general")
            from .engine import new_id, utc_now

            bid = new_id("brd")
            self.eng.store.conn().execute(
                "INSERT INTO boards(board_id, forum_id, name, visibility, created_at) VALUES(?,?,?,?,?)",
                (bid, forum_id, name, self.eng.get_forum(forum_id)["visibility"], utc_now()),
            )
            return {"applied": "board_adjust", "board_id": bid, "name": name}
        if kind == "content_moderation_policy":
            return {"applied": "content_moderation_policy", "policy": body}
        if kind == "dissolve_forum":
            # Mark dissolving — actual seal requires confirm path separately for safety
            return {"applied": "dissolve_forum_authorized", "note": "call dissolve_forum(confirm=True) after resolution"}
        if kind == "forum_cooperation":
            return {"applied": "forum_cooperation_authorized", "body": body, "note": "Foederatio binds Foedus treaty separately"}
        if kind == "joint_topic_create":
            return {"applied": "joint_topic_authorized", "body": body}
        raise ValidationError("unhandled proposal kind", kind=kind)

    # ----- delegation -----
    def delegate(
        self,
        actor,
        forum_id: str,
        *,
        grantee_id: str,
        scopes: list[str],
        expires_hours: int | None = 24,
    ) -> dict[str, Any]:
        if not self.eng._is_forum_member(forum_id, actor.principal_id, roles=("founder", "governor", "admin")):
            raise Forbidden("cannot delegate")
        if not self.eng._is_forum_member(forum_id, grantee_id):
            raise Forbidden("grantee not a member")
        for s in scopes:
            if s not in DELEGATION_SCOPES:
                raise ValidationError("invalid scope", scope=s)
            if s in ("read_private_content", "export_content_key"):
                raise Forbidden("delegation cannot include private decrypt")
        from .engine import new_id

        did = new_id("dlg")
        now = _utc()
        expires = None
        if expires_hours is not None:
            expires = (datetime.now(timezone.utc) + timedelta(hours=expires_hours)).replace(microsecond=0).isoformat()
        self.eng.store.conn().execute(
            "INSERT INTO delegations(delegation_id, forum_id, grantor_id, grantee_id, scope, expires_at, status, created_at) "
            "VALUES(?,?,?,?,?,?,?,?)",
            (did, forum_id, actor.principal_id, grantee_id, json.dumps(scopes), expires, "active", now),
        )
        # Optional role stamp
        self.eng.store.conn().execute(
            "UPDATE forum_members SET role='delegated_governor' "
            "WHERE forum_id=? AND principal_id=? AND status='active' AND role NOT IN ('founder','governor','admin')",
            (forum_id, grantee_id),
        )
        self.eng._audit(forum_id, "delegation.created", actor.principal_id, {"delegation_id": did, "scopes": scopes})
        self.eng.store.conn().commit()
        return {"delegation_id": did, "grantee_id": grantee_id, "scopes": scopes, "expires_at": expires}

    def revoke_delegation(self, actor, delegation_id: str) -> dict[str, Any]:
        row = self.eng.store.conn().execute(
            "SELECT * FROM delegations WHERE delegation_id=?", (delegation_id,)
        ).fetchone()
        if not row:
            raise NotFound("delegation not found")
        if not (
            actor.principal_id == row["grantor_id"]
            or self.eng._is_forum_member(row["forum_id"], actor.principal_id, roles=("founder", "governor", "admin"))
        ):
            raise Forbidden("cannot revoke delegation")
        now = _utc()
        self.eng.store.conn().execute(
            "UPDATE delegations SET status='revoked', revoked_at=? WHERE delegation_id=?",
            (now, delegation_id),
        )
        # Downgrade role if no other active delegations
        other = self.eng.store.conn().execute(
            "SELECT 1 FROM delegations WHERE forum_id=? AND grantee_id=? AND status='active' AND delegation_id!=?",
            (row["forum_id"], row["grantee_id"], delegation_id),
        ).fetchone()
        if not other:
            self.eng.store.conn().execute(
                "UPDATE forum_members SET role='member' WHERE forum_id=? AND principal_id=? AND role='delegated_governor'",
                (row["forum_id"], row["grantee_id"]),
            )
        self.eng._audit(row["forum_id"], "delegation.revoked", actor.principal_id, {"delegation_id": delegation_id})
        self.eng.store.conn().commit()
        return {"delegation_id": delegation_id, "status": "revoked"}

    def assert_delegation_active(self, forum_id: str, principal_id: str, scope: str) -> bool:
        return self._has_scope(forum_id, principal_id, scope)

    # ----- content moderation / appeals -----
    def moderate(self, actor, forum_id: str, *, target_type: str, target_id: str, action: str, reason: str = "") -> dict[str, Any]:
        if not (
            self.eng._is_forum_member(forum_id, actor.principal_id, roles=("founder", "governor", "admin", "moderator"))
            or self._has_scope(forum_id, actor.principal_id, "moderate_content")
        ):
            raise Forbidden("cannot moderate")
        from .engine import new_id

        aid = new_id("cact")
        now = _utc()
        self.eng.store.conn().execute(
            "INSERT INTO content_actions(action_id, forum_id, target_type, target_id, action, actor_id, reason, status, created_at) "
            "VALUES(?,?,?,?,?,?,?,?,?)",
            (aid, forum_id, target_type, target_id, action, actor.principal_id, reason, "active", now),
        )
        if target_type == "post" and action == "hide":
            # Soft-hide: mark topic/post via audit only — body remains sealed, not decrypted
            pass
        self.eng._audit(forum_id, "content.moderated", actor.principal_id, {"action_id": aid, "action": action})
        self.eng.store.conn().commit()
        return {"action_id": aid, "status": "active", "note": "moderation ≠ decrypt"}

    def appeal(self, actor, forum_id: str, action_id: str, *, reason: str) -> dict[str, Any]:
        from .engine import new_id

        ap = new_id("apl")
        now = _utc()
        self.eng.store.conn().execute(
            "INSERT INTO appeals(appeal_id, forum_id, action_id, appellant_id, reason, status, created_at) "
            "VALUES(?,?,?,?,?,?,?)",
            (ap, forum_id, action_id, actor.principal_id, reason, "open", now),
        )
        self.eng.store.conn().commit()
        return {"appeal_id": ap, "status": "open"}

    def decide_appeal(self, actor, appeal_id: str, *, uphold: bool) -> dict[str, Any]:
        row = self.eng.store.conn().execute("SELECT * FROM appeals WHERE appeal_id=?", (appeal_id,)).fetchone()
        if not row:
            raise NotFound("appeal not found")
        if not self.eng._is_forum_member(row["forum_id"], actor.principal_id, roles=("founder", "governor", "admin", "auditor")):
            raise Forbidden("cannot decide appeal")
        now = _utc()
        decision = "upheld" if uphold else "overturned"
        self.eng.store.conn().execute(
            "UPDATE appeals SET status='decided', decided_at=?, decided_by=?, decision=? WHERE appeal_id=?",
            (now, actor.principal_id, decision, appeal_id),
        )
        if decision == "overturned":
            self.eng.store.conn().execute(
                "UPDATE content_actions SET status='overturned' WHERE action_id=?",
                (row["action_id"],),
            )
        self.eng.store.conn().commit()
        return {"appeal_id": appeal_id, "decision": decision}

    # ----- notifications (interface only) -----
    def _notify(self, forum_id: str, channel: str, event_kind: str, payload: dict[str, Any]) -> None:
        from .engine import new_id

        self.eng.store.conn().execute(
            "INSERT INTO notify_outbox(notify_id, forum_id, channel, event_kind, payload, status, created_at) "
            "VALUES(?,?,?,?,?,?,?)",
            (new_id("ntf"), forum_id, channel, event_kind, json.dumps(payload), "INTERFACE_ONLY", _utc()),
        )

    # ----- crash-consistency helper -----
    def resolution_state(self, resolution_id: str) -> dict[str, Any]:
        row = self.eng.store.conn().execute(
            "SELECT * FROM resolutions WHERE resolution_id=?", (resolution_id,)
        ).fetchone()
        if not row:
            raise NotFound("resolution not found")
        return dict(row)
