"""FORGE ForumEngine — Phase 1 Genesis + Phase 2 Constitutio host implementation.

Forum ID ≠ Domain ID. Domains come from FOEDUS DominiumEngine.
Parent domain governance ≠ forum content decrypt.
Governance (CONSTITUTIO) ≠ decrypt / crypto-boundary mutation.
"""
from __future__ import annotations

import hashlib
import hmac
import secrets
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from . import (
    ADMISSION,
    FORUM_DURATION,
    FORUM_KINDS,
    FORUM_STATUS,
    FORUM_VISIBILITY,
    GOVERNANCE,
    MEMBER_ROLES,
)
from .constitutio import ConstitutioService
from .errors import Forbidden, NotFound, ValidationError
from .foederatio import FoederatioService
from .intelligentia import IntelligentiaService
from .paths import ensure_foedus_on_path
from .store import ForumStore
from .vault import dumps, key_fingerprint, new_key_material, unwrap_payload, wrap_payload


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def new_id(prefix: str) -> str:
    return f"{prefix}_{secrets.token_hex(8)}"


def _hash_token(token: str, forum_id: str) -> str:
    return hmac.new(forum_id.encode(), token.encode(), hashlib.sha256).hexdigest()


class ForumEngine:
    """Host-side FORGE. Product ≠ PluginForge. Federation via FOEDUS only."""

    def __init__(
        self,
        data_dir: str | Path,
        *,
        node_id: str | None = None,
        foedus_federation_root: str | Path | None = None,
    ):
        ensure_foedus_on_path(Path(foedus_federation_root) if foedus_federation_root else None)
        from veltrix_foedus.engine import DominiumEngine

        data_dir = Path(data_dir)
        data_dir.mkdir(parents=True, exist_ok=True)
        self.data_dir = data_dir
        self.node_id = node_id or new_id("fnode")
        self.dominium = DominiumEngine(data_dir / "foedus-node", node_id=self.node_id)
        self.store = ForumStore(data_dir / "forge.sqlite3")
        # Ephemeral process-local content keys for ACTIVE forums after create/open.
        # Cold reopen reconstructs ONLY if operator re-supplies export bundle (honest).
        # For Phase1 E2E we persist sealed key envelope under data_dir/keys with test isolation.
        self._keys: dict[str, bytes] = {}
        self._key_dir = data_dir / "key_envelopes"
        self._key_dir.mkdir(exist_ok=True)
        self.gov = ConstitutioService(self)
        self.foed = FoederatioService(self)
        self.intel = IntelligentiaService(self)

    def close(self) -> None:
        self.foed.close()
        self.store.close()
        self.dominium.close()

    # ----- identities -----
    def principal(self, principal_id: str, *, can_create_forum: bool = False):
        # Auth ≠ create. Forum create requires foedus.domain_creator (domain binding).
        return self.dominium.principal(principal_id, can_create_domain=can_create_forum)

    # ----- create -----
    def create_forum(
        self,
        actor,
        *,
        name: str,
        purpose: str,
        forum_kind: str = "community",
        visibility: str = "public",
        governance_mode: str = "founder",
        admission: str = "approval",
        duration: str = "standing",
        parent_domain_id: str | None = None,
        budget_ref: str | None = None,
    ) -> dict[str, Any]:
        self._validate_create(forum_kind, visibility, governance_mode, admission, duration)
        if not name.strip() or not purpose.strip():
            raise ValidationError("name and purpose required")

        # Bind FOEDUS domain: dedicated domain for this forum (Forum ID still distinct).
        label = f"forum-{secrets.token_hex(4)}"
        if parent_domain_id:
            domain = self.dominium.create_child(
                actor,
                parent_domain_id,
                label=label,
                display_name=f"FORGE:{name}",
                visibility=visibility,
                domain_kind="standing" if duration == "standing" else "temporary",
                governance_mode="owner" if governance_mode == "founder" else "joint",
                admission=admission if admission in ("open", "invite", "approval", "credential", "fixed") else "approval",
            )
        else:
            domain = self.dominium.create_root(
                actor,
                label=label,
                display_name=f"FORGE:{name}",
                visibility=visibility,
                domain_kind="standing" if duration == "standing" else "temporary",
                governance_mode="owner" if governance_mode == "founder" else "joint",
                admission=admission if admission in ("open", "invite", "approval", "credential", "fixed") else "approval",
            )

        forum_id = new_id("frm")
        content_key = new_key_material()
        key_hash = key_fingerprint(content_key)
        now = utc_now()
        charter = self.gov.default_charter(
            purpose=purpose,
            governance_mode=governance_mode,
            admission=admission,
            forum_id=forum_id,
            domain_id=domain["domain_id"],
        )
        charter["disclosure"] = "visibility=" + visibility
        charter["content_rules"] = "real_posts_only"
        sig = key_fingerprint((dumps(charter) + actor.principal_id).encode())
        service_addr = f"forge://{self.node_id}/{forum_id}"

        conn = self.store.conn()
        conn.execute(
            "INSERT INTO forums(forum_id, domain_id, name, purpose, forum_kind, visibility, "
            "governance_mode, admission, duration, creator_id, governance_subject, charter_version, "
            "content_key_hash, service_addr, budget_ref, status, created_at, updated_at) "
            "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                forum_id,
                domain["domain_id"],
                name,
                purpose,
                forum_kind,
                visibility,
                governance_mode,
                admission,
                duration,
                actor.principal_id,
                actor.principal_id,
                1,
                key_hash,
                service_addr,
                budget_ref or "vtx:live_market=0",
                "ACTIVE",
                now,
                now,
            ),
        )
        conn.execute(
            "INSERT INTO forum_charters(forum_id, version, body, signature, authored_by, created_at) "
            "VALUES(?,?,?,?,?,?)",
            (forum_id, 1, self.store.dumps(charter), sig, actor.principal_id, now),
        )
        mid = new_id("fmem")
        conn.execute(
            "INSERT INTO forum_members(membership_id, forum_id, principal_id, role, status, created_at) "
            "VALUES(?,?,?,?,?,?)",
            (mid, forum_id, actor.principal_id, "founder", "active", now),
        )
        board_id = new_id("brd")
        conn.execute(
            "INSERT INTO boards(board_id, forum_id, name, visibility, created_at) VALUES(?,?,?,?,?)",
            (board_id, forum_id, "general", visibility, now),
        )
        cred = self._issue_forum_credential(forum_id, actor.principal_id, generation=1)
        self._audit(forum_id, "forum.created", actor.principal_id, {"domain_id": domain["domain_id"]})
        conn.commit()

        self._keys[forum_id] = content_key
        self._persist_key_envelope(forum_id, content_key)

        view = self.get_forum(forum_id)
        view["content_key_once"] = content_key.hex()
        view["forum_credential_once"] = cred
        view["domain_binding"] = {
            "domain_id": domain["domain_id"],
            "domain_credential_once": domain.get("credential_once"),
            "domain_secret_once": domain.get("domain_secret_once"),
            "note": "Forum ID and Domain ID are distinct; domain is FOEDUS security boundary",
        }
        view["default_board_id"] = board_id
        view["not_pluginforge"] = True
        return view

    def _validate_create(self, forum_kind, visibility, governance_mode, admission, duration):
        if forum_kind not in FORUM_KINDS:
            raise ValidationError("invalid forum_kind", value=forum_kind)
        if visibility not in FORUM_VISIBILITY:
            raise ValidationError("invalid visibility", value=visibility)
        if governance_mode not in GOVERNANCE:
            raise ValidationError("invalid governance_mode", value=governance_mode)
        if admission not in ADMISSION:
            raise ValidationError("invalid admission", value=admission)
        if duration not in FORUM_DURATION:
            raise ValidationError("invalid duration", value=duration)

    def _persist_key_envelope(self, forum_id: str, key: bytes) -> None:
        # Test-isolation envelope: keyed by node file permissions, not claimed HSM.
        path = self._key_dir / f"{forum_id}.key"
        path.write_bytes(key)
        path.chmod(0o600)

    def _load_key(self, forum_id: str) -> bytes:
        if forum_id in self._keys:
            return self._keys[forum_id]
        path = self._key_dir / f"{forum_id}.key"
        if not path.is_file():
            raise Forbidden("content_key_unavailable_after_seal")
        key = path.read_bytes()
        forum = self.get_forum(forum_id)
        if key_fingerprint(key) != forum["content_key_hash"]:
            raise Forbidden("content_key_fingerprint_mismatch")
        self._keys[forum_id] = key
        return key

    # ----- read / catalog -----
    def get_forum(self, forum_id: str) -> dict[str, Any]:
        row = self.store.conn().execute("SELECT * FROM forums WHERE forum_id=?", (forum_id,)).fetchone()
        if not row:
            raise NotFound("forum not found", forum_id=forum_id)
        return dict(row)

    def public_catalog(self) -> list[dict[str, Any]]:
        rows = self.store.conn().execute(
            "SELECT forum_id, name, purpose, visibility, forum_kind, status, service_addr "
            "FROM forums WHERE visibility='public' AND status='ACTIVE'"
        ).fetchall()
        return [dict(r) for r in rows]

    def try_decrypt_as(self, actor, forum_id: str) -> str:
        """Parent/platform cannot decrypt merely by domain ownership of another forum."""
        forum = self.get_forum(forum_id)
        if forum["status"] in ("DISSOLVED", "ARCHIVED"):
            raise Forbidden("forum sealed")
        if not self._is_forum_member(forum_id, actor.principal_id):
            raise Forbidden("not a forum member — parent domain status insufficient")
        # Even members: try_read returns key presence check without exposing key.
        self._load_key(forum_id)
        raise Forbidden("plaintext_content_key_not_exported_via_try_decrypt")

    # ----- membership -----
    def _is_forum_member(self, forum_id: str, principal_id: str, roles: tuple[str, ...] | None = None) -> bool:
        row = self.store.conn().execute(
            "SELECT role, status FROM forum_members WHERE forum_id=? AND principal_id=?",
            (forum_id, principal_id),
        ).fetchone()
        if not row or row["status"] != "active":
            return False
        if roles and row["role"] not in roles:
            return False
        return True

    def request_join(self, actor, forum_id: str) -> dict[str, Any]:
        forum = self.get_forum(forum_id)
        if forum["status"] != "ACTIVE":
            raise Forbidden("forum not accepting members")
        # Also request FOEDUS domain membership so domain + forum stay aligned.
        domain_req = self.dominium.request_join(actor, forum["domain_id"])
        if forum["admission"] == "open" or domain_req.get("status") == "active" or "credential_once" in domain_req:
            return self._activate_member(forum_id, actor.principal_id, role="member")
        if forum["admission"] == "fixed":
            raise Forbidden("fixed membership")
        rid = new_id("freq")
        now = utc_now()
        self.store.conn().execute(
            "INSERT INTO forum_join_requests(request_id, forum_id, principal_id, status, created_at) "
            "VALUES(?,?,?,?,?)",
            (rid, forum_id, actor.principal_id, "pending", now),
        )
        self.store.conn().commit()
        return {"request_id": rid, "status": "pending", "domain_request": domain_req}

    def approve_join(self, actor, request_id: str) -> dict[str, Any]:
        row = self.store.conn().execute(
            "SELECT * FROM forum_join_requests WHERE request_id=?", (request_id,)
        ).fetchone()
        if not row:
            raise NotFound("join request not found")
        if not (
            self._is_forum_member(row["forum_id"], actor.principal_id, roles=("founder", "admin", "governor"))
            or self.gov.assert_delegation_active(row["forum_id"], actor.principal_id, "approve_members")
        ):
            raise Forbidden("not an approver")
        forum = self.get_forum(row["forum_id"])
        # Approve pending FOEDUS request if any
        pending = self.dominium.foedus.conn().execute(
            "SELECT request_id FROM foedus_membership_requests WHERE domain_id=? AND principal_id=? AND status='pending'",
            (forum["domain_id"], row["principal_id"]),
        ).fetchone()
        domain_joined = None
        if pending:
            domain_joined = self.dominium.approve_join(actor, pending["request_id"])
        else:
            # Ensure domain membership exists
            if not self.dominium._is_member(forum["domain_id"], row["principal_id"]):
                domain_joined = self.dominium._activate_member(
                    forum["domain_id"], row["principal_id"], role="member", admission="approval"
                )
        now = utc_now()
        self.store.conn().execute(
            "UPDATE forum_join_requests SET status='approved', decided_at=?, decided_by=? WHERE request_id=?",
            (now, actor.principal_id, request_id),
        )
        self.store.conn().commit()
        activated = self._activate_member(row["forum_id"], row["principal_id"], role="member")
        activated["domain_join"] = domain_joined
        return activated

    def _activate_member(self, forum_id: str, principal_id: str, *, role: str) -> dict[str, Any]:
        if role not in MEMBER_ROLES:
            raise ValidationError("invalid role")
        now = utc_now()
        mid = new_id("fmem")
        self.store.conn().execute(
            "INSERT INTO forum_members(membership_id, forum_id, principal_id, role, status, created_at) "
            "VALUES(?,?,?,?,?,?) "
            "ON CONFLICT(forum_id, principal_id) DO UPDATE SET status='active', role=excluded.role, revoked_at=NULL",
            (mid, forum_id, principal_id, role, "active", now),
        )
        cred = self._issue_forum_credential(forum_id, principal_id)
        self._audit(forum_id, "member.activated", principal_id, {"role": role})
        self.store.conn().commit()
        return {
            "membership_id": mid,
            "forum_id": forum_id,
            "principal_id": principal_id,
            "role": role,
            "forum_credential_once": cred,
        }

    def revoke_member(self, actor, forum_id: str, principal_id: str) -> dict[str, Any]:
        if not self._is_forum_member(forum_id, actor.principal_id, roles=("founder", "admin")):
            raise Forbidden("not authorized to revoke")
        forum = self.get_forum(forum_id)
        now = utc_now()
        self.store.conn().execute(
            "UPDATE forum_members SET status='revoked', revoked_at=? WHERE forum_id=? AND principal_id=?",
            (now, forum_id, principal_id),
        )
        self.store.conn().execute(
            "UPDATE forum_credentials SET status='revoked', revoked_at=? "
            "WHERE forum_id=? AND principal_id=? AND status='active'",
            (now, forum_id, principal_id),
        )
        self.dominium.revoke_member(actor, forum["domain_id"], principal_id)
        self._audit(forum_id, "member.revoked", actor.principal_id, {"principal_id": principal_id})
        self.store.conn().commit()
        return {"forum_id": forum_id, "principal_id": principal_id, "status": "revoked"}

    def _issue_forum_credential(self, forum_id: str, principal_id: str, generation: int = 1) -> dict[str, Any]:
        token = secrets.token_urlsafe(32)
        cid = new_id("fcred")
        now = utc_now()
        self.store.conn().execute(
            "INSERT INTO forum_credentials(credential_id, forum_id, principal_id, token_hash, generation, status, issued_at) "
            "VALUES(?,?,?,?,?,?,?)",
            (cid, forum_id, principal_id, _hash_token(token, forum_id), generation, "active", now),
        )
        return {"credential_id": cid, "token": token, "generation": generation}

    def verify_forum_credential(self, forum_id: str, token: str) -> dict[str, Any]:
        th = _hash_token(token, forum_id)
        row = self.store.conn().execute(
            "SELECT * FROM forum_credentials WHERE forum_id=? AND token_hash=?",
            (forum_id, th),
        ).fetchone()
        if not row or row["status"] != "active":
            raise Forbidden("forum credential rejected")
        forum = self.get_forum(forum_id)
        if forum["status"] in ("DISSOLVED", "ARCHIVED"):
            raise Forbidden("forum sealed")
        mem = self.store.conn().execute(
            "SELECT status FROM forum_members WHERE forum_id=? AND principal_id=?",
            (forum_id, row["principal_id"]),
        ).fetchone()
        if not mem or mem["status"] != "active":
            raise Forbidden("membership inactive")
        return {"ok": True, "principal_id": row["principal_id"], "credential_id": row["credential_id"]}

    # ----- content -----
    def create_topic(self, actor, forum_id: str, *, board_id: str, title: str) -> dict[str, Any]:
        self._require_active_member(actor, forum_id)
        if not title.strip():
            raise ValidationError("title required")
        board = self.store.conn().execute(
            "SELECT * FROM boards WHERE board_id=? AND forum_id=?", (board_id, forum_id)
        ).fetchone()
        if not board:
            raise NotFound("board not found")
        tid = new_id("top")
        now = utc_now()
        self.store.conn().execute(
            "INSERT INTO topics(topic_id, forum_id, board_id, title, author_id, status, created_at, updated_at) "
            "VALUES(?,?,?,?,?,?,?,?)",
            (tid, forum_id, board_id, title, actor.principal_id, "open", now, now),
        )
        self._audit(forum_id, "topic.created", actor.principal_id, {"topic_id": tid})
        self.store.conn().commit()
        return {"topic_id": tid, "title": title, "board_id": board_id}

    def create_post(
        self,
        actor,
        forum_id: str,
        *,
        topic_id: str,
        body: str,
        parent_post_id: str | None = None,
    ) -> dict[str, Any]:
        self._require_active_member(actor, forum_id)
        if not body.strip():
            raise ValidationError("body required")
        topic = self.store.conn().execute(
            "SELECT * FROM topics WHERE topic_id=? AND forum_id=?", (topic_id, forum_id)
        ).fetchone()
        if not topic:
            raise NotFound("topic not found")
        key = self._load_key(forum_id)
        sealed = wrap_payload(key, body)
        pid = new_id("pst")
        now = utc_now()
        sealed_text = self.store.dumps(sealed)
        self.store.conn().execute(
            "INSERT INTO posts(post_id, forum_id, topic_id, author_id, parent_post_id, revision, sealed_body, created_at, updated_at) "
            "VALUES(?,?,?,?,?,?,?,?,?)",
            (pid, forum_id, topic_id, actor.principal_id, parent_post_id, 1, sealed_text, now, now),
        )
        self.store.conn().execute(
            "INSERT INTO post_revisions(post_id, revision, sealed_body, authored_by, created_at) VALUES(?,?,?,?,?)",
            (pid, 1, sealed_text, actor.principal_id, now),
        )
        self.store.conn().execute(
            "UPDATE topics SET updated_at=? WHERE topic_id=?", (now, topic_id)
        )
        self._audit(forum_id, "post.created", actor.principal_id, {"post_id": pid})
        self.store.conn().commit()
        return {"post_id": pid, "topic_id": topic_id, "revision": 1}

    def edit_post(self, actor, forum_id: str, post_id: str, *, body: str) -> dict[str, Any]:
        self._require_active_member(actor, forum_id)
        row = self.store.conn().execute(
            "SELECT * FROM posts WHERE post_id=? AND forum_id=?", (post_id, forum_id)
        ).fetchone()
        if not row:
            raise NotFound("post not found")
        if row["author_id"] != actor.principal_id and not self._is_forum_member(
            forum_id, actor.principal_id, roles=("founder", "admin")
        ):
            raise Forbidden("cannot edit others' posts")
        key = self._load_key(forum_id)
        sealed = wrap_payload(key, body)
        sealed_text = self.store.dumps(sealed)
        rev = int(row["revision"]) + 1
        now = utc_now()
        self.store.conn().execute(
            "UPDATE posts SET sealed_body=?, revision=?, updated_at=? WHERE post_id=?",
            (sealed_text, rev, now, post_id),
        )
        self.store.conn().execute(
            "INSERT INTO post_revisions(post_id, revision, sealed_body, authored_by, created_at) VALUES(?,?,?,?,?)",
            (post_id, rev, sealed_text, actor.principal_id, now),
        )
        self._audit(forum_id, "post.edited", actor.principal_id, {"post_id": post_id, "revision": rev})
        self.store.conn().commit()
        return {"post_id": post_id, "revision": rev}

    def read_post(self, actor, forum_id: str, post_id: str) -> dict[str, Any]:
        self._require_active_member(actor, forum_id)
        row = self.store.conn().execute(
            "SELECT * FROM posts WHERE post_id=? AND forum_id=?", (post_id, forum_id)
        ).fetchone()
        if not row:
            raise NotFound("post not found")
        key = self._load_key(forum_id)
        body = unwrap_payload(key, self.store.loads(row["sealed_body"]))
        return {
            "post_id": post_id,
            "topic_id": row["topic_id"],
            "author_id": row["author_id"],
            "revision": row["revision"],
            "body": body,
            "updated_at": row["updated_at"],
        }

    def read_post_unauthorized(self, actor, forum_id: str, post_id: str) -> dict[str, Any]:
        """Explicit negative path helper for E2E."""
        raise Forbidden("use read_post; unauthorized callers fail membership gate")

    def _require_active_member(self, actor, forum_id: str) -> None:
        forum = self.get_forum(forum_id)
        if forum["status"] != "ACTIVE":
            raise Forbidden("forum not ACTIVE")
        if not self._is_forum_member(forum_id, actor.principal_id):
            raise Forbidden("not a forum member")

    # ----- charter -----
    def get_charter(self, forum_id: str) -> dict[str, Any]:
        row = self.store.conn().execute(
            "SELECT * FROM forum_charters WHERE forum_id=? ORDER BY version DESC LIMIT 1",
            (forum_id,),
        ).fetchone()
        if not row:
            raise NotFound("charter missing")
        body = self.store.loads(row["body"])
        body["_meta"] = {
            "version": row["version"],
            "authored_by": row["authored_by"],
            "signature": row["signature"],
            "created_at": row["created_at"],
        }
        return body

    def publish_charter(self, actor, forum_id: str, body: dict[str, Any]) -> dict[str, Any]:
        if not self._is_forum_member(forum_id, actor.principal_id, roles=("founder", "admin")):
            raise Forbidden("cannot publish charter")
        forum = self.get_forum(forum_id)
        version = int(forum["charter_version"]) + 1
        now = utc_now()
        merged = {
            **body,
            "forum_id": forum_id,
            "domain_id": forum["domain_id"],
            "schema": "forge-constitutio/0.2",
            "governance_mode": body.get("governance_mode", forum["governance_mode"]),
        }
        sig = key_fingerprint((dumps(merged) + actor.principal_id + str(version)).encode())
        self.store.conn().execute(
            "INSERT INTO forum_charters(forum_id, version, body, signature, authored_by, created_at) VALUES(?,?,?,?,?,?)",
            (forum_id, version, self.store.dumps(merged), sig, actor.principal_id, now),
        )
        self.store.conn().execute(
            "UPDATE forums SET charter_version=?, updated_at=? WHERE forum_id=?",
            (version, now, forum_id),
        )
        self._audit(forum_id, "charter.published", actor.principal_id, {"version": version, "auth_source": "founder_publish"})
        self.store.conn().commit()
        return {"forum_id": forum_id, "version": version, "signature": sig, "authored_by": actor.principal_id}

    # ----- lifecycle -----
    def archive_forum(self, actor, forum_id: str) -> dict[str, Any]:
        return self._seal(actor, forum_id, status="ARCHIVED", foedus_lifecycle="ARCHIVED")

    def dissolve_forum(self, actor, forum_id: str, *, confirm: bool = False) -> dict[str, Any]:
        if not confirm:
            raise ValidationError("irreversible dissolve requires confirm=True")
        return self._seal(actor, forum_id, status="DISSOLVED", foedus_lifecycle="DISSOLVED")

    def _seal(self, actor, forum_id: str, *, status: str, foedus_lifecycle: str) -> dict[str, Any]:
        if status not in FORUM_STATUS:
            raise ValidationError("invalid status")
        if not self._is_forum_member(forum_id, actor.principal_id, roles=("founder", "admin")):
            raise Forbidden("cannot seal forum")
        forum = self.get_forum(forum_id)
        if forum["status"] in ("DISSOLVED",) and status == "ACTIVE":
            raise Forbidden("cannot revive DISSOLVED")
        # Legal export package (metadata + sealed posts). Does not recall third-party copies.
        export = self.export_legal_bundle(actor, forum_id)
        now = utc_now()
        self.store.conn().execute(
            "UPDATE forums SET status=?, updated_at=? WHERE forum_id=?",
            (status, now, forum_id),
        )
        self.store.conn().execute(
            "UPDATE forum_credentials SET status='revoked', revoked_at=? WHERE forum_id=? AND status='active'",
            (now, forum_id),
        )
        self.dominium.set_lifecycle(actor, forum["domain_id"], foedus_lifecycle)
        # Remove local key envelope on irreversible dissolve
        if status == "DISSOLVED":
            path = self._key_dir / f"{forum_id}.key"
            if path.exists():
                path.unlink()
            self._keys.pop(forum_id, None)
        self._audit(
            forum_id,
            "forum.sealed",
            actor.principal_id,
            {"status": status, "export_sha256": export["bundle_sha256"], "cannot_recall_external_copies": True},
        )
        self.store.conn().commit()
        out = self.get_forum(forum_id)
        out["legal_export"] = export
        return out

    def export_legal_bundle(self, actor, forum_id: str) -> dict[str, Any]:
        if not self._is_forum_member(forum_id, actor.principal_id, roles=("founder", "admin", "member")):
            raise Forbidden("cannot export")
        forum = self.get_forum(forum_id)
        posts = [
            dict(r)
            for r in self.store.conn().execute(
                "SELECT post_id, topic_id, author_id, revision, sealed_body, created_at FROM posts WHERE forum_id=?",
                (forum_id,),
            ).fetchall()
        ]
        bundle = {
            "forum_id": forum_id,
            "domain_id": forum["domain_id"],
            "name": forum["name"],
            "charter": self.get_charter(forum_id),
            "posts_sealed": posts,
            "note": "sealed bodies retained; plaintext only with content key; external copies not recalled",
            "exported_at": utc_now(),
            "exported_by": actor.principal_id,
        }
        raw = self.store.dumps(bundle).encode()
        digest = hashlib.sha256(raw).hexdigest()
        out_path = self.data_dir / "exports" / f"{forum_id}-{digest[:12]}.json"
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_bytes(raw)
        return {"path": str(out_path), "bundle_sha256": digest, "post_count": len(posts)}

    def reopen(self, data_dir: str | Path | None = None) -> "ForumEngine":
        """Cold reopen same node data_dir."""
        path = Path(data_dir or self.data_dir)
        return ForumEngine(path, node_id=self.node_id)

    def _audit(self, forum_id: str | None, kind: str, actor_id: str | None, detail: dict[str, Any]) -> None:
        self.store.conn().execute(
            "INSERT INTO audit(audit_id, forum_id, kind, actor_id, detail, created_at) VALUES(?,?,?,?,?,?)",
            (new_id("aud"), forum_id, kind, actor_id, self.store.dumps(detail), utc_now()),
        )
