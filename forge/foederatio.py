"""FORGE Phase 3 FOEDERATIO — forum diplomacy atop FOEDUS Treaty/Dominium.

FORGE owns forum business relations. FOEDUS owns trust/treaty/domain authority.
Does not invent a parallel federation stack. Cross-WAN/QEMU and Bridge SBA are
reported honestly when unavailable.
"""
from __future__ import annotations

import hashlib
import json
import threading
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import TYPE_CHECKING, Any
from urllib.parse import urlparse

from . import CITE_MODES, RELATION_KINDS
from .errors import Forbidden, NotFound, ValidationError
from .paths import ensure_foedus_on_path
from .vault import dumps

if TYPE_CHECKING:
    from .engine import ForumEngine

# Honest capability matrix for this host candidate
INTEGRATION = {
    "dominium": "LIVE",
    "v_treaty": "LIVE_LOCAL_DUAL_HOST_HTTP",
    "v_trust": "LIVE_VIA_TREATY",
    "v_discovery": "LIVE_VIA_TREATY_AND_DOMINIUM_PUBLIC_CATALOG",
    "v_routing": "STUB_MODULE_USES_TREATY_ROUTES",  # treaty/routing.py is docstring-only
    "sba_bridge": "INTERFACE_ONLY",  # bridge/ reserved; local gate enforced in FORGE
    "v_mail": "INTERFACE_ONLY",
    "v_lens": "INTERFACE_ONLY",
    "prisma": "INTERFACE_ONLY",
    "cross_node_qemu_wan": "BLOCKED",
    "engineering_center_8775": "BLOCKED",
}


def _utc() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _digest(obj: Any) -> str:
    return hashlib.sha256(dumps(obj).encode()).hexdigest()


class _TreatyHTTP(ThreadingHTTPServer):
    """Minimal localhost gateway for real TreatyEngine transport (not WAN)."""

    def __init__(self, engine):
        self.treaty_engine = engine
        ensure_foedus_on_path()
        from veltrix_treaty.api import TreatyAPI

        self.api = TreatyAPI(engine, resolve_actor=lambda h: "forge-gateway")
        super().__init__(("127.0.0.1", 0), self._handler())

    def _handler(self):
        api = self.api

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):  # noqa: A003
                return

            def _handle(self, method):
                parsed = urlparse(self.path)
                length = int(self.headers.get("Content-Length") or 0)
                body = self.rfile.read(length) if length else b""
                code, payload = api.handle(method, parsed.path, dict(self.headers), body, parsed.query)
                data = json.dumps(payload).encode()
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def do_GET(self):  # noqa: N802
                self._handle("GET")

            def do_POST(self):  # noqa: N802
                self._handle("POST")

        return H


class FoederatioService:
    def __init__(self, engine: "ForumEngine"):
        self.eng = engine
        self.treaty = None
        self._http: _TreatyHTTP | None = None
        self._http_thread: threading.Thread | None = None
        self._fed_forum_id: str | None = None
        self.integration = dict(INTEGRATION)

    def close(self) -> None:
        if self._http is not None:
            try:
                self._http.shutdown()
            except Exception:
                pass
            try:
                self._http.server_close()
            except Exception:
                pass
            self._http = None
        if self.treaty is not None:
            try:
                self.treaty.store.close()
            except Exception:
                pass
            self.treaty = None

    # ----- federation enable (one forum/domain per node for Phase3) -----
    def enable_federation(self, forum_id: str, *, identity_id: str) -> dict[str, Any]:
        forum = self.eng.get_forum(forum_id)
        if self.treaty is not None:
            raise ValidationError("federation already enabled on this node")
        ensure_foedus_on_path()
        from veltrix_treaty.engine import TreatyEngine
        from veltrix_treaty.store import Store

        store_path = self.eng.data_dir / "treaty.sqlite3"
        self.treaty = TreatyEngine(Store(store_path), allow_private_endpoints=True)
        self._http = _TreatyHTTP(self.treaty)
        self._http_thread = threading.Thread(target=self._http.serve_forever, daemon=True)
        self._http_thread.start()
        port = self._http.server_address[1]
        endpoint = f"http://127.0.0.1:{port}"
        boot = self.treaty.bootstrap_node(
            domain_id=forum["domain_id"],
            domain_name=forum["name"],
            identity_id=identity_id,
            gateway_endpoint=endpoint,
        )
        self._fed_forum_id = forum_id
        self._ensure_gate(forum_id)
        self.eng._audit(forum_id, "federation.enabled", identity_id, {"endpoint": endpoint, "mode": "LOCAL_DUAL_HOST_HTTP"})
        return {
            "forum_id": forum_id,
            "domain_id": forum["domain_id"],
            "gateway_endpoint": endpoint,
            "descriptor": boot["descriptor"],
            "transport": "LOCAL_DUAL_HOST_HTTP",
            "cross_node_qemu_wan": "BLOCKED",
        }

    def descriptor(self) -> dict[str, Any]:
        self._require_treaty()
        return self.treaty.descriptor()

    def _require_treaty(self):
        if self.treaty is None:
            raise Forbidden("federation not enabled")

    def _ensure_gate(self, forum_id: str) -> None:
        row = self.eng.store.conn().execute(
            "SELECT 1 FROM sba_gates WHERE forum_id=?", (forum_id,)
        ).fetchone()
        if row:
            return
        now = _utc()
        self.eng.store.conn().execute(
            "INSERT INTO sba_gates(forum_id, outbound_open, inbound_open, allowed_peers, note, updated_at, bridge_status) "
            "VALUES(?,?,?,?,?,?,?)",
            (forum_id, 1, 1, "[]", "local FORGE gate; Bridge SBA INTERFACE_ONLY", now, "INTERFACE_ONLY"),
        )
        self.eng.store.conn().commit()

    # ----- discovery -----
    def public_forum_directory(self) -> list[dict[str, Any]]:
        """Public forums only — never reveals private forum existence."""
        rows = self.eng.store.conn().execute(
            "SELECT forum_id, domain_id, name, purpose, visibility, forum_kind, status, service_addr, "
            "governance_mode FROM forums WHERE visibility='public' AND status='ACTIVE'"
        ).fetchall()
        out = []
        for r in rows:
            item = dict(r)
            item["discoverable"] = True
            item["research_focus"] = item.get("purpose")
            item["cooperation_open"] = True
            # Domain public catalog cross-check (Dominium)
            dom_cat = {d["domain_id"] for d in self.eng.dominium.public_catalog()}
            item["domain_public"] = item["domain_id"] in dom_cat
            out.append(item)
        return out

    def discover(self, actor, *, query: str | None = None) -> dict[str, Any]:
        # Authorization: any principal may see public directory; private never listed
        items = self.public_forum_directory()
        if query:
            q = query.lower()
            items = [i for i in items if q in i["name"].lower() or q in (i.get("purpose") or "").lower()]
        return {
            "items": items,
            "private_forums_leaked": False,
            "source": "forge_public_catalog+dominium_public_catalog",
        }

    def assert_private_absent(self, private_forum_id: str) -> None:
        for item in self.public_forum_directory():
            if item["forum_id"] == private_forum_id:
                raise Forbidden("private forum leaked into public directory")
        # Error path must not encode existence
        raise_msg_safe = "not_found_or_not_public"
        row = self.eng.store.conn().execute(
            "SELECT visibility FROM forums WHERE forum_id=?", (private_forum_id,)
        ).fetchone()
        if row and row["visibility"] == "private":
            # Probe as anonymous discovery result
            found = any(i["forum_id"] == private_forum_id for i in self.discover(None)["items"])
            if found:
                raise Forbidden("private forum leaked")
            return
        raise NotFound(raise_msg_safe)

    # ----- SBA local gate -----
    def set_gate(
        self,
        actor,
        forum_id: str,
        *,
        outbound_open: bool | None = None,
        inbound_open: bool | None = None,
        allowed_peers: list[str] | None = None,
    ) -> dict[str, Any]:
        if not self.eng._is_forum_member(forum_id, actor.principal_id, roles=("founder", "governor", "admin")):
            raise Forbidden("cannot set gate")
        self._ensure_gate(forum_id)
        row = dict(self.eng.store.conn().execute("SELECT * FROM sba_gates WHERE forum_id=?", (forum_id,)).fetchone())
        now = _utc()
        out_o = int(row["outbound_open"] if outbound_open is None else outbound_open)
        in_o = int(row["inbound_open"] if inbound_open is None else inbound_open)
        peers = json.dumps(allowed_peers) if allowed_peers is not None else row["allowed_peers"]
        self.eng.store.conn().execute(
            "UPDATE sba_gates SET outbound_open=?, inbound_open=?, allowed_peers=?, updated_at=? WHERE forum_id=?",
            (out_o, in_o, peers, now, forum_id),
        )
        self.eng.store.conn().commit()
        return {
            "forum_id": forum_id,
            "outbound_open": bool(out_o),
            "inbound_open": bool(in_o),
            "allowed_peers": json.loads(peers),
            "bridge_status": "INTERFACE_ONLY",
        }

    def _gate_allows(self, forum_id: str, *, direction: str, peer_forum_id: str | None) -> bool:
        self._ensure_gate(forum_id)
        row = self.eng.store.conn().execute("SELECT * FROM sba_gates WHERE forum_id=?", (forum_id,)).fetchone()
        if direction == "outbound" and not row["outbound_open"]:
            return False
        if direction == "inbound" and not row["inbound_open"]:
            return False
        peers = json.loads(row["allowed_peers"])
        if peers and peer_forum_id and peer_forum_id not in peers:
            return False
        return True

    # ----- diplomacy -----
    def propose_cooperation(
        self,
        actor,
        forum_id: str,
        *,
        peer_forum_id: str,
        peer_domain_id: str,
        relation_kind: str,
        terms: dict[str, Any],
        peer_engine: "ForumEngine | None" = None,
    ) -> dict[str, Any]:
        if relation_kind not in RELATION_KINDS:
            raise ValidationError("invalid relation_kind")
        if not self.eng._is_forum_member(forum_id, actor.principal_id, roles=("founder", "governor", "admin")):
            raise Forbidden("cannot propose cooperation")
        if not self._gate_allows(forum_id, direction="outbound", peer_forum_id=peer_forum_id):
            raise Forbidden("outbound gate closed")
        forum = self.eng.get_forum(forum_id)
        if peer_forum_id == forum_id:
            raise ValidationError("cannot cooperate with self")
        # Local governance approval artifact via CONSTITUTIO founder path or proposal
        from .engine import new_id

        prop = self.eng.gov.create_proposal(
            actor,
            forum_id,
            kind="forum_cooperation",
            body={
                "peer_forum_id": peer_forum_id,
                "peer_domain_id": peer_domain_id,
                "relation_kind": relation_kind,
                "terms": terms,
            },
            decision_rule="founder_decide" if forum["governance_mode"] == "founder" else "member_majority",
        )
        closed = self.eng.gov.close_and_resolve(actor, prop["proposal_id"], force_founder_decide=True)
        if closed["status"] != "passed":
            raise Forbidden("cooperation not approved by local governance")
        exec_res = self.eng.gov.execute_resolution(actor, closed["resolution_id"])
        now = _utc()
        terms_full = {
            **terms,
            "forum_id": forum_id,
            "domain_id": forum["domain_id"],
            "peer_forum_id": peer_forum_id,
            "peer_domain_id": peer_domain_id,
            "relation_kind": relation_kind,
            "charter_version": forum["charter_version"],
            "approval": exec_res,
            "note": "application relation ≠ security credential",
        }
        existing = self.eng.store.conn().execute(
            "SELECT relation_id, status FROM forum_relations WHERE forum_id=? AND peer_forum_id=?",
            (forum_id, peer_forum_id),
        ).fetchone()
        if existing and existing["status"] == "active":
            raise Forbidden("relation already active")
        if existing:
            rid = existing["relation_id"]
            self.eng.store.conn().execute(
                "UPDATE forum_relations SET relation_kind=?, treaty_id=NULL, status='proposed', terms=?, "
                "approval_evidence=?, updated_at=?, revoked_at=NULL WHERE relation_id=?",
                (relation_kind, dumps(terms_full), dumps(exec_res), now, rid),
            )
        else:
            rid = new_id("rel")
            self.eng.store.conn().execute(
                "INSERT INTO forum_relations(relation_id, forum_id, peer_forum_id, peer_domain_id, relation_kind, "
                "treaty_id, status, terms, approval_evidence, created_at, updated_at) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                (
                    rid,
                    forum_id,
                    peer_forum_id,
                    peer_domain_id,
                    relation_kind,
                    None,
                    "proposed",
                    dumps(terms_full),
                    dumps(exec_res),
                    now,
                    now,
                ),
            )
        self.eng.store.conn().commit()
        self._notify(forum_id, "vmail", "cooperation.proposed", {"relation_id": rid})
        return {"relation_id": rid, "status": "proposed", "terms": terms_full, "awaiting_peer": True}

    def accept_cooperation(
        self,
        actor,
        forum_id: str,
        *,
        peer_relation: dict[str, Any],
        peer_engine: "ForumEngine",
    ) -> dict[str, Any]:
        """Peer accepts — requires own governance + mutual Foedus Treaty when federation enabled."""
        if not self.eng._is_forum_member(forum_id, actor.principal_id, roles=("founder", "governor", "admin")):
            raise Forbidden("cannot accept cooperation")
        if not self._gate_allows(forum_id, direction="inbound", peer_forum_id=peer_relation["forum_id"]):
            raise Forbidden("inbound gate closed")
        forum = self.eng.get_forum(forum_id)
        peer_forum_id = peer_relation["forum_id"]
        peer_domain_id = peer_relation["domain_id"]
        prop = self.eng.gov.create_proposal(
            actor,
            forum_id,
            kind="forum_cooperation",
            body={"accept": True, "peer_forum_id": peer_forum_id, "peer_domain_id": peer_domain_id},
            decision_rule="founder_decide" if forum["governance_mode"] == "founder" else "member_majority",
        )
        closed = self.eng.gov.close_and_resolve(actor, prop["proposal_id"], force_founder_decide=True)
        exec_res = self.eng.gov.execute_resolution(actor, closed["resolution_id"])
        from .engine import new_id

        now = _utc()
        terms = {
            "accepted_peer_relation": peer_relation.get("relation_id"),
            "forum_id": forum_id,
            "domain_id": forum["domain_id"],
            "peer_forum_id": peer_forum_id,
            "peer_domain_id": peer_domain_id,
            "approval": exec_res,
        }
        existing = self.eng.store.conn().execute(
            "SELECT relation_id FROM forum_relations WHERE forum_id=? AND peer_forum_id=?",
            (forum_id, peer_forum_id),
        ).fetchone()
        kind = peer_relation.get("relation_kind", "exchange")
        if existing:
            rid = existing["relation_id"]
            self.eng.store.conn().execute(
                "UPDATE forum_relations SET relation_kind=?, treaty_id=NULL, status='accepted_pending_treaty', "
                "terms=?, approval_evidence=?, updated_at=?, revoked_at=NULL WHERE relation_id=?",
                (kind, dumps(terms), dumps(exec_res), now, rid),
            )
        else:
            rid = new_id("rel")
            self.eng.store.conn().execute(
                "INSERT INTO forum_relations(relation_id, forum_id, peer_forum_id, peer_domain_id, relation_kind, "
                "treaty_id, status, terms, approval_evidence, created_at, updated_at) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                (
                    rid,
                    forum_id,
                    peer_forum_id,
                    peer_domain_id,
                    kind,
                    None,
                    "accepted_pending_treaty",
                    dumps(terms),
                    dumps(exec_res),
                    now,
                    now,
                ),
            )
        self.eng.store.conn().commit()
        return {"relation_id": rid, "status": "accepted_pending_treaty", "approval": exec_res}

    def establish_treaty(
        self,
        actor,
        forum_id: str,
        *,
        peer_engine: "ForumEngine",
        local_relation_id: str,
        peer_relation_id: str,
        treaty_body: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Real V-Treaty bilateral activation via localhost gateways (not WAN)."""
        self._require_treaty()
        peer_fed = peer_engine.foed
        peer_fed._require_treaty()
        if not self._gate_allows(forum_id, direction="outbound", peer_forum_id=None):
            raise Forbidden("outbound gate closed")

        da, db = self.descriptor(), peer_fed.descriptor()
        self.treaty.import_peer(db, actor=actor.principal_id, auto_trust=True)
        peer_actor = peer_engine.principal(peer_engine.get_forum(peer_fed._fed_forum_id)["creator_id"], can_create_forum=True)
        # Use peer founder identity from their bootstrap — re-bootstrap uses same identity_id
        peer_identity = peer_fed.treaty.local_node()["identity_id"]
        peer_fed.treaty.import_peer(da, actor=peer_identity, auto_trust=True)

        local_forum = self.eng.get_forum(forum_id)
        peer_forum = peer_engine.get_forum(peer_fed._fed_forum_id)
        body = {
            "purpose": "forge_forum_cooperation",
            "forum_ids": [forum_id, peer_forum["forum_id"]],
            "allowed_share": ["public_topics", "authorized_citations", "joint_topics"],
            "allowed_services": ["forge.cite", "forge.joint_topic", "forge.event"],
            "communication_scope": "bilateral_forum_events",
            "resource_limits": {"max_message_rate": 100},
            "revoke_policy": "either_party_terminate",
            "governance_approvals": {
                "local_relation_id": local_relation_id,
                "peer_relation_id": peer_relation_id,
            },
            **(treaty_body or {}),
        }
        prop = self.treaty.propose(actor.principal_id, peer_forum["domain_id"], treaty_type="communication", body=body)
        self.treaty.push_proposal_to_peer(prop["proposal_id"])
        props_b = peer_fed.treaty.store.fetchall(
            "SELECT proposal_id FROM proposals WHERE from_domain_id=?",
            (local_forum["domain_id"],),
        )
        if not props_b:
            raise Forbidden("peer did not receive treaty proposal")
        pid_b = props_b[0]["proposal_id"]
        peer_fed.treaty.accept_proposal(peer_identity, pid_b)
        self.treaty.sign_proposal(actor.principal_id, prop["proposal_id"])
        peer_fed.treaty.sign_proposal(peer_identity, pid_b)
        ta = self.treaty.negotiation.get_treaty(prop["treaty_id"])
        tb = peer_fed.treaty.negotiation.get_treaty(prop["treaty_id"])
        if ta["status"] != "active" or tb["status"] != "active":
            raise Forbidden("treaty not active on both sides", a=ta["status"], b=tb["status"])

        now = _utc()
        for eng, rid in ((self.eng, local_relation_id), (peer_engine, peer_relation_id)):
            eng.store.conn().execute(
                "UPDATE forum_relations SET treaty_id=?, status='active', updated_at=? WHERE relation_id=?",
                (prop["treaty_id"], now, rid),
            )
            # Issue cooperation credential (app layer; not a Foedus substitute)
            from .engine import new_id
            import secrets
            import hmac

            token = secrets.token_urlsafe(24)
            th = hmac.new(rid.encode(), token.encode(), hashlib.sha256).hexdigest()
            eng.store.conn().execute(
                "INSERT INTO fed_credentials(credential_id, relation_id, forum_id, token_hash, status, issued_at) "
                "VALUES(?,?,?,?,?,?)",
                (new_id("fcred"), rid, eng.foed._fed_forum_id, th, "active", now),
            )
            eng.store.conn().commit()

        self.eng._audit(forum_id, "treaty.active", actor.principal_id, {"treaty_id": prop["treaty_id"]})
        return {
            "treaty_id": prop["treaty_id"],
            "status": "active",
            "canonical_digest": ta["canonical_digest"],
            "transport": "LOCAL_DUAL_HOST_HTTP",
            "cross_node_qemu_wan": "BLOCKED",
            "note": "application relation bound to Foedus treaty; relation alone is not a security credential",
        }

    def get_relation(self, relation_id: str) -> dict[str, Any]:
        row = self.eng.store.conn().execute(
            "SELECT * FROM forum_relations WHERE relation_id=?", (relation_id,)
        ).fetchone()
        if not row:
            raise NotFound("relation not found")
        d = dict(row)
        d["terms"] = json.loads(d["terms"])
        return d

    def active_relation_to(self, forum_id: str, peer_forum_id: str) -> dict[str, Any]:
        row = self.eng.store.conn().execute(
            "SELECT * FROM forum_relations WHERE forum_id=? AND peer_forum_id=? AND status='active'",
            (forum_id, peer_forum_id),
        ).fetchone()
        if not row:
            raise Forbidden("no active relation")
        return dict(row)

    # ----- citations / sharing -----
    def cite_content(
        self,
        actor,
        forum_id: str,
        *,
        source_forum_id: str,
        source_content_id: str,
        source_engine: "ForumEngine",
        mode: str = "reference",
        auth_scope: str = "treaty_share",
    ) -> dict[str, Any]:
        if mode not in CITE_MODES:
            raise ValidationError("invalid cite mode")
        rel = self.active_relation_to(forum_id, source_forum_id)
        if not self._gate_allows(forum_id, direction="inbound", peer_forum_id=source_forum_id):
            raise Forbidden("inbound gate closed")
        src_forum = source_engine.get_forum(source_forum_id)
        if src_forum["visibility"] == "private" and mode in ("authorized_copy", "excerpt"):
            # Private content may not be copied into another forum without explicit owner grant —
            # Phase3: deny default private copy to public/restricted peers
            dst = self.eng.get_forum(forum_id)
            if dst["visibility"] == "public":
                raise Forbidden("cannot republish private content to public forum")
        post = source_engine.store.conn().execute(
            "SELECT * FROM posts WHERE post_id=? AND forum_id=?",
            (source_content_id, source_forum_id),
        ).fetchone()
        if not post:
            # allow topic cite
            topic = source_engine.store.conn().execute(
                "SELECT * FROM topics WHERE topic_id=? AND forum_id=?",
                (source_content_id, source_forum_id),
            ).fetchone()
            if not topic:
                raise NotFound("source content not found")
            payload = {"type": "topic", "title": topic["title"], "topic_id": topic["topic_id"]}
            version = 1
        else:
            if src_forum["visibility"] == "private":
                raise Forbidden("private post cite requires owner decrypt path — denied by default")
            payload = {
                "type": "post",
                "post_id": post["post_id"],
                "revision": post["revision"],
                "sealed_body": post["sealed_body"],
            }
            version = int(post["revision"])
        digest = _digest(payload)
        from .engine import new_id

        cid = new_id("cite")
        now = _utc()
        self.eng.store.conn().execute(
            "INSERT INTO content_citations(citation_id, forum_id, source_forum_id, source_content_id, "
            "source_version, mode, integrity_sha256, auth_scope, relation_id, created_at, created_by) "
            "VALUES(?,?,?,?,?,?,?,?,?,?,?)",
            (
                cid,
                forum_id,
                source_forum_id,
                source_content_id,
                version,
                mode,
                digest,
                auth_scope,
                rel["relation_id"],
                now,
                actor.principal_id,
            ),
        )
        self.eng.store.conn().commit()
        return {
            "citation_id": cid,
            "source_forum_id": source_forum_id,
            "source_content_id": source_content_id,
            "source_version": version,
            "integrity_sha256": digest,
            "mode": mode,
            "ownership_transferred": False,
        }

    # ----- joint topics -----
    def create_joint_topic(
        self,
        actor,
        forum_id: str,
        *,
        peer_forum_id: str,
        title: str,
        peer_engine: "ForumEngine",
        participants: list[str] | None = None,
    ) -> dict[str, Any]:
        rel = self.active_relation_to(forum_id, peer_forum_id)
        if not self.eng._is_forum_member(forum_id, actor.principal_id):
            raise Forbidden("not a member")
        from .engine import new_id

        jid = new_id("jtop")
        now = _utc()
        scope = {
            "participants": participants or [actor.principal_id],
            "note": "joint topic ≠ merged forums; membership not auto-shared",
        }
        peer_rel = peer_engine.foed.active_relation_to(peer_forum_id, forum_id)
        self.eng.store.conn().execute(
            "INSERT INTO joint_topics(joint_topic_id, relation_id, title, owner_forum_id, peer_forum_id, "
            "access_scope, status, created_at) VALUES(?,?,?,?,?,?,?,?)",
            (jid, rel["relation_id"], title, forum_id, peer_forum_id, dumps(scope), "active", now),
        )
        peer_engine.store.conn().execute(
            "INSERT INTO joint_topics(joint_topic_id, relation_id, title, owner_forum_id, peer_forum_id, "
            "access_scope, status, created_at) VALUES(?,?,?,?,?,?,?,?)",
            (jid, peer_rel["relation_id"], title, forum_id, peer_forum_id, dumps(scope), "active", now),
        )
        self.eng.store.conn().commit()
        peer_engine.store.conn().commit()
        return {"joint_topic_id": jid, "title": title, "merged_forums": False}

    def joint_post(
        self,
        actor,
        forum_id: str,
        joint_topic_id: str,
        *,
        body: str,
        peer_engine: "ForumEngine",
    ) -> dict[str, Any]:
        row = self.eng.store.conn().execute(
            "SELECT * FROM joint_topics WHERE joint_topic_id=? AND status='active'",
            (joint_topic_id,),
        ).fetchone()
        if not row:
            raise NotFound("joint topic not found")
        if forum_id not in (row["owner_forum_id"], row["peer_forum_id"]):
            raise Forbidden("forum not party to joint topic")
        if not self.eng._is_forum_member(forum_id, actor.principal_id):
            raise Forbidden("not a member of posting forum")
        rel = self.active_relation_to(forum_id, row["peer_forum_id"] if forum_id == row["owner_forum_id"] else row["owner_forum_id"])
        if rel["status"] != "active":
            raise Forbidden("relation not active")
        from .engine import new_id
        from .vault import new_key_material, wrap_payload

        # Ephemeral joint seal — not sharing forum content keys
        key = new_key_material()
        sealed = wrap_payload(key, body)
        # Discard key after seal for host demo — peer gets sealed envelope via event (INTERFACE for Prisma)
        sealed_text = dumps(sealed)
        body_hash = hashlib.sha256(body.encode()).hexdigest()
        pid = new_id("jpost")
        now = _utc()
        for eng in (self.eng, peer_engine):
            eng.store.conn().execute(
                "INSERT INTO joint_posts(joint_post_id, joint_topic_id, author_forum_id, author_id, body_hash, sealed_body, created_at) "
                "VALUES(?,?,?,?,?,?,?)",
                (pid, joint_topic_id, forum_id, actor.principal_id, body_hash, sealed_text, now),
            )
            eng.store.conn().commit()
        return {"joint_post_id": pid, "body_hash": body_hash, "prisma": "INTERFACE_ONLY"}

    # ----- events / offline -----
    def enqueue_event(
        self,
        actor,
        forum_id: str,
        *,
        peer_forum_id: str,
        event_kind: str,
        payload: dict[str, Any],
        offline: bool = False,
    ) -> dict[str, Any]:
        if not self._gate_allows(forum_id, direction="outbound", peer_forum_id=peer_forum_id):
            raise Forbidden("outbound gate closed")
        rel = self.active_relation_to(forum_id, peer_forum_id)
        from .engine import new_id

        eid = new_id("fevt")
        digest = _digest(payload)
        now = _utc()
        status = "queued" if offline else "pending_deliver"
        self.eng.store.conn().execute(
            "INSERT INTO fed_events(event_id, forum_id, peer_forum_id, treaty_id, event_kind, payload, "
            "payload_digest, status, created_at) VALUES(?,?,?,?,?,?,?,?,?)",
            (eid, forum_id, peer_forum_id, rel["treaty_id"], event_kind, dumps(payload), digest, status, now),
        )
        self.eng.store.conn().commit()
        return {"event_id": eid, "status": status, "payload_digest": digest, "transport_ack": False, "remote_accept": False, "persisted_remote": False}

    def deliver_event(self, event_id: str, *, peer_engine: "ForumEngine") -> dict[str, Any]:
        row = self.eng.store.conn().execute("SELECT * FROM fed_events WHERE event_id=?", (event_id,)).fetchone()
        if not row:
            raise NotFound("event not found")
        if not self._gate_allows(row["forum_id"], direction="outbound", peer_forum_id=row["peer_forum_id"]):
            raise Forbidden("outbound gate closed")
        if not peer_engine.foed._gate_allows(row["peer_forum_id"], direction="inbound", peer_forum_id=row["forum_id"]):
            raise Forbidden("peer inbound gate closed")
        # Dedupe on peer by event_id
        existing = peer_engine.store.conn().execute(
            "SELECT 1 FROM fed_events WHERE event_id=?", (event_id,)
        ).fetchone()
        now = _utc()
        duplicate = False
        if existing:
            duplicate = True
        else:
            peer_engine.store.conn().execute(
                "INSERT INTO fed_events(event_id, forum_id, peer_forum_id, treaty_id, event_kind, payload, "
                "payload_digest, status, created_at, delivered_at, ack_stage) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                (
                    row["event_id"],
                    row["peer_forum_id"],
                    row["forum_id"],
                    row["treaty_id"],
                    row["event_kind"],
                    row["payload"],
                    row["payload_digest"],
                    "received",
                    row["created_at"],
                    now,
                    "persisted",
                ),
            )
            peer_engine.store.conn().commit()
        self.eng.store.conn().execute(
            "UPDATE fed_events SET status=?, delivered_at=?, ack_stage=? WHERE event_id=?",
            ("delivered" if not duplicate else "delivered_duplicate", now, "persisted", event_id),
        )
        self.eng.store.conn().commit()
        # Optional real treaty message when federation live
        treaty_delivery = None
        if self.treaty and row["treaty_id"] and not duplicate:
            try:
                peer_identity = peer_engine.foed.treaty.local_node()["identity_id"]
                treaty_delivery = self.treaty.send_message(
                    self.treaty.local_node()["identity_id"],
                    treaty_id=row["treaty_id"],
                    recipient_identity_id=peer_identity,
                    encrypted_payload=row["payload_digest"] * 2,
                    message_type="forge.event",
                )
            except Exception as e:
                treaty_delivery = {"error": str(e), "ok": False}
        return {
            "event_id": event_id,
            "duplicate": duplicate,
            "transport_ack": True,
            "remote_accept": True,
            "persisted_remote": not duplicate,
            "treaty_delivery": treaty_delivery,
            "note": "transport ACK ≠ proof of durable remote forum content save beyond fed_events row",
        }

    # ----- revoke / terminate -----
    def revoke_cooperation(self, actor, relation_id: str, *, peer_engine: "ForumEngine | None" = None) -> dict[str, Any]:
        rel = self.get_relation(relation_id)
        if not self.eng._is_forum_member(rel["forum_id"], actor.principal_id, roles=("founder", "governor", "admin")):
            raise Forbidden("cannot revoke")
        now = _utc()
        self.eng.store.conn().execute(
            "UPDATE forum_relations SET status='revoked', revoked_at=?, updated_at=? WHERE relation_id=?",
            (now, now, relation_id),
        )
        self.eng.store.conn().execute(
            "UPDATE fed_credentials SET status='revoked', revoked_at=? WHERE relation_id=? AND status='active'",
            (now, relation_id),
        )
        # Cancel pending undelivered events
        self.eng.store.conn().execute(
            "UPDATE fed_events SET status='cancelled' WHERE forum_id=? AND peer_forum_id=? AND status IN ('queued','pending_deliver')",
            (rel["forum_id"], rel["peer_forum_id"]),
        )
        treaty_out = None
        if rel.get("treaty_id") and self.treaty:
            try:
                treaty_out = self.treaty.terminate_treaty(actor.principal_id, rel["treaty_id"])
            except Exception as e:
                treaty_out = {"error": str(e)}
        self.eng.store.conn().commit()
        if peer_engine is not None:
            prow = peer_engine.store.conn().execute(
                "SELECT relation_id FROM forum_relations WHERE forum_id=? AND peer_forum_id=? AND status='active'",
                (rel["peer_forum_id"], rel["forum_id"]),
            ).fetchone()
            if prow:
                peer_engine.store.conn().execute(
                    "UPDATE forum_relations SET status='revoked', revoked_at=?, updated_at=? WHERE relation_id=?",
                    (now, now, prow["relation_id"]),
                )
                peer_engine.store.conn().execute(
                    "UPDATE fed_credentials SET status='revoked', revoked_at=? WHERE relation_id=? AND status='active'",
                    (now, prow["relation_id"]),
                )
                peer_engine.store.conn().commit()
        self.eng._audit(rel["forum_id"], "cooperation.revoked", actor.principal_id, {"relation_id": relation_id})
        return {
            "relation_id": relation_id,
            "status": "revoked",
            "treaty": treaty_out,
            "history_retained": True,
            "peer_data_destroyed": False,
        }

    def verify_credential(self, relation_id: str, token_hash: str) -> dict[str, Any]:
        row = self.eng.store.conn().execute(
            "SELECT * FROM fed_credentials WHERE relation_id=? AND token_hash=?",
            (relation_id, token_hash),
        ).fetchone()
        if not row or row["status"] != "active":
            raise Forbidden("cooperation credential rejected")
        rel = self.get_relation(relation_id)
        if rel["status"] != "active":
            raise Forbidden("relation not active")
        return {"ok": True, "relation_id": relation_id}

    def _notify(self, forum_id: str, channel: str, event_kind: str, payload: dict[str, Any]) -> None:
        from .engine import new_id

        self.eng.store.conn().execute(
            "INSERT INTO notify_outbox(notify_id, forum_id, channel, event_kind, payload, status, created_at) "
            "VALUES(?,?,?,?,?,?,?)",
            (new_id("ntf"), forum_id, channel, event_kind, dumps(payload), "INTERFACE_ONLY", _utc()),
        )
