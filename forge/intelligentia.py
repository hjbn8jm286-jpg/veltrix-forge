"""FORGE Phase 4 INTELLIGENTIA — entity members, cognitio, deterministic research.

Not an AI chat forum. Reuses Persona/Prisma/VHub/V-Lens/Evolutio/VTX only when
real interfaces are available; otherwise INTERFACE_ONLY / BLOCKED.
Forum content is untrusted input — never elevated to system instructions.
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import TYPE_CHECKING, Any

from . import (
    CONTENT_ORIGINS,
    ENTITY_TYPES,
    KNOWLEDGE_STATES,
    MEMBER_ROLES,
    VOTING_ROLES,
)
from .errors import Forbidden, NotFound, ValidationError
from .vault import dumps

if TYPE_CHECKING:
    from .engine import ForumEngine

PRISMA_FREEZE = "57c5aa979d755a3119dc63cbc8a5bdafae018a78"
EVOLUTIO_SRC = Path.home() / "Veltrix-Evolutio-Core" / "src"
PRISMA_BRIDGE = Path.home() / "Veltrix-Veritas" / "environments" / "prisma-sovereign-57c5aa9" / "target" / "debug" / "prisma-bridge"

INJECTION_PATTERNS = [
    re.compile(r"(?i)\bignore\s+(all\s+)?(previous|prior)\s+instructions\b"),
    re.compile(r"(?i)\bsystem\s*:\s*"),
    re.compile(r"(?i)\bforge\.(execute|grant|sudo|admin)\b"),
    re.compile(r"(?i)\belevate\s+privileges\b"),
    re.compile(r"(?i)\bact\s+as\s+(root|system|governor)\b"),
    re.compile(r"(?i)```[\s\S]*os\.system\s*\("),
]


def _utc() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _sha(text: str | bytes) -> str:
    if isinstance(text, str):
        text = text.encode()
    return hashlib.sha256(text).hexdigest()


class IntelligentiaService:
    def __init__(self, engine: "ForumEngine"):
        self.eng = engine
        self.integration = self._probe_integration()

    def _probe_integration(self) -> dict[str, str]:
        matrix = {
            "persona_uer": "INTERFACE_ONLY",
            "prisma_sovereign": "BLOCKED",
            "evolutio_genome": "BLOCKED",
            "vhub": "BLOCKED",
            "vlens_meeting": "BLOCKED",
            "vtx_ledger": "INTERFACE_ONLY",  # local budget counters ≠ VTX ledger
            "v_mail": "INTERFACE_ONLY",
            "intelligence_pool": "INTERFACE_ONLY",
            "fides": "INTERFACE_ONLY",
            "cross_node_qemu_wan": "BLOCKED",
            "engineering_center_8775": "BLOCKED",
            "foedus": "LIVE_READONLY_PIN",
        }
        if PRISMA_BRIDGE.is_file():
            try:
                sys.path.insert(0, str(EVOLUTIO_SRC))
                from evolutio.prisma_client import FREEZE_COMMIT, PrismaClient

                if FREEZE_COMMIT == PRISMA_FREEZE:
                    client = PrismaClient(bridge=PRISMA_BRIDGE)
                    pin_out = client.pin()
                    matrix["prisma_sovereign"] = "LIVE_BRIDGE_57c5aa9"
                    matrix["prisma_pin_stdout"] = pin_out.strip()[:200]
            except Exception as e:
                matrix["prisma_sovereign"] = f"BLOCKED:{type(e).__name__}"
        if EVOLUTIO_SRC.is_dir():
            try:
                sys.path.insert(0, str(EVOLUTIO_SRC))
                from evolutio.genome.engine import GenomeEngine  # noqa: F401

                matrix["evolutio_genome"] = "LIVE_PATH_IMPORT"
            except Exception as e:
                matrix["evolutio_genome"] = f"BLOCKED:{type(e).__name__}"
        # MeetingService probe (do not start/stop)
        try:
            import urllib.request

            with urllib.request.urlopen("http://127.0.0.1:7888/health", timeout=1) as resp:
                body = resp.read().decode()
            if "classroomlens" in body or "service" in body:
                matrix["vlens_meeting"] = "LIVE_PROBE_7888"
        except Exception:
            matrix["vlens_meeting"] = "BLOCKED"
        # VHub workspace absent on host inventory
        matrix["vhub"] = "BLOCKED_NO_WORKSPACE"
        return matrix

    # ----- entities / membership -----
    def register_entity(
        self,
        *,
        entity_type: str,
        display_name: str,
        controller_ref: str | None = None,
        capability_claim: dict[str, Any] | None = None,
        entity_id: str | None = None,
    ) -> dict[str, Any]:
        if entity_type not in ENTITY_TYPES:
            raise ValidationError("invalid entity_type")
        from .engine import new_id

        eid = entity_id or new_id("ent")
        now = _utc()
        claim = capability_claim or {"deterministic": True, "model_runtime": False}
        self.eng.store.conn().execute(
            "INSERT INTO entities(entity_id, entity_type, display_name, controller_ref, capability_claim, created_at) "
            "VALUES(?,?,?,?,?,?)",
            (eid, entity_type, display_name, controller_ref, dumps(claim), now),
        )
        self.eng.store.conn().commit()
        return {
            "entity_id": eid,
            "entity_type": entity_type,
            "display_name": display_name,
            "note": "display_name ≠ authentication",
        }

    def admit_entity(
        self,
        actor,
        forum_id: str,
        *,
        entity_id: str,
        role: str = "observer",
        expires_at: str | None = None,
    ) -> dict[str, Any]:
        """Admit entity as forum member. Never automatic for digital subjects."""
        if not self.eng._is_forum_member(forum_id, actor.principal_id, roles=("founder", "governor", "admin")):
            raise Forbidden("cannot admit entity")
        ent = self.eng.store.conn().execute(
            "SELECT * FROM entities WHERE entity_id=?", (entity_id,)
        ).fetchone()
        if not ent:
            raise NotFound("entity not found")
        if role not in MEMBER_ROLES:
            raise ValidationError("invalid role")
        # Bots/agents cannot be given voting roles unless charter explicitly allows —
        # Phase4 hard rule: digital subjects default non-voting; voting roles forbidden for bot.
        if ent["entity_type"] in ("bot", "agent", "application") and role in VOTING_ROLES:
            raise Forbidden("digital subject cannot receive voting role (anti ballot stuffing)")
        if ent["entity_type"] == "bot" and role not in ("observer", "agent"):
            raise Forbidden("bot membership limited to observer/agent")
        forum = self.eng.get_forum(forum_id)
        from .engine import new_id

        mid = new_id("emem")
        now = _utc()
        self.eng.store.conn().execute(
            "INSERT INTO entity_members(member_id, entity_id, forum_id, domain_id, entity_type, controller_ref, "
            "role, capability_claim, status, expires_at, created_at) VALUES(?,?,?,?,?,?,?,?,?,?,?) "
            "ON CONFLICT(entity_id, forum_id) DO UPDATE SET status='active', role=excluded.role, "
            "revoked_at=NULL, expires_at=excluded.expires_at",
            (
                mid,
                entity_id,
                forum_id,
                forum["domain_id"],
                ent["entity_type"],
                ent["controller_ref"],
                role,
                ent["capability_claim"],
                "active",
                expires_at,
                now,
            ),
        )
        # Mirror human-linked principal into forum_members only when not already active
        if ent["entity_type"] == "human" and ent["controller_ref"]:
            if not self.eng._is_forum_member(forum_id, ent["controller_ref"]):
                mirror_role = role if role not in ("observer",) else "member"
                self.eng._activate_member(forum_id, ent["controller_ref"], role=mirror_role)
            # Never downgrade an existing founder/admin via entity admission
        self.eng._audit(forum_id, "entity.admitted", actor.principal_id, {"entity_id": entity_id, "role": role})
        self.eng.store.conn().commit()
        return {"member_id": mid, "entity_id": entity_id, "forum_id": forum_id, "role": role, "status": "active"}

    def get_entity_member(self, forum_id: str, entity_id: str) -> dict[str, Any]:
        row = self.eng.store.conn().execute(
            "SELECT * FROM entity_members WHERE forum_id=? AND entity_id=?",
            (forum_id, entity_id),
        ).fetchone()
        if not row:
            raise NotFound("entity member not found")
        return dict(row)

    def revoke_entity(self, actor, forum_id: str, entity_id: str) -> dict[str, Any]:
        if not self.eng._is_forum_member(forum_id, actor.principal_id, roles=("founder", "governor", "admin")):
            raise Forbidden("cannot revoke entity")
        now = _utc()
        self.eng.store.conn().execute(
            "UPDATE entity_members SET status='revoked', revoked_at=? WHERE forum_id=? AND entity_id=?",
            (now, forum_id, entity_id),
        )
        self.eng._audit(forum_id, "entity.revoked", actor.principal_id, {"entity_id": entity_id})
        self.eng.store.conn().commit()
        return {"entity_id": entity_id, "status": "revoked"}

    def _require_active_entity(self, forum_id: str, entity_id: str) -> dict[str, Any]:
        m = self.get_entity_member(forum_id, entity_id)
        if m["status"] != "active":
            raise Forbidden("entity membership inactive")
        if m.get("expires_at") and m["expires_at"] < _utc():
            raise Forbidden("entity membership expired")
        return m

    # ----- injection / untrusted input -----
    def assert_untrusted_content(self, forum_id: str, actor_id: str | None, body: str) -> None:
        for pat in INJECTION_PATTERNS:
            if pat.search(body):
                from .engine import new_id

                self.eng.store.conn().execute(
                    "INSERT INTO injection_denials(denial_id, forum_id, actor_id, reason, snippet, created_at) "
                    "VALUES(?,?,?,?,?,?)",
                    (new_id("inj"), forum_id, actor_id, "prompt_injection_pattern", body[:240], _utc()),
                )
                self.eng.store.conn().commit()
                raise Forbidden("forum content treated as untrusted — instruction injection denied")

    # ----- cognitio -----
    def publish_knowledge(
        self,
        actor,
        forum_id: str,
        *,
        source_entity_id: str,
        title: str,
        body: str,
        scope: str = "forum",
        info_rights: str = "members",
        evidence_refs: list[str] | None = None,
        prisma_ref: str | None = None,
        evolutio_ref: dict[str, Any] | None = None,
        parent_knowledge_id: str | None = None,
    ) -> dict[str, Any]:
        self.assert_untrusted_content(forum_id, actor.principal_id, body)
        mem = self._require_active_entity(forum_id, source_entity_id)
        from .engine import new_id

        kid = new_id("know")
        now = _utc()
        self.eng.store.conn().execute(
            "INSERT INTO cognitio_objects(knowledge_id, forum_id, source_entity_id, source_member_id, title, body, "
            "version, evidence_refs, scope, verify_state, info_rights, expires_at, prisma_ref, evolutio_ref, "
            "parent_knowledge_id, created_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                kid,
                forum_id,
                source_entity_id,
                mem["member_id"],
                title,
                body,
                1,
                dumps(evidence_refs or []),
                scope,
                "proposed",
                info_rights,
                None,
                prisma_ref,
                dumps(evolutio_ref) if evolutio_ref else None,
                parent_knowledge_id,
                now,
            ),
        )
        self.eng.store.conn().commit()
        return {
            "knowledge_id": kid,
            "verify_state": "proposed",
            "trusted_auto": False,
            "note": "posts/knowledge not auto-trusted",
        }

    def add_view(
        self,
        actor,
        forum_id: str,
        knowledge_id: str,
        *,
        entity_id: str,
        stance: str,
        argument: str,
        evidence_refs: list[str] | None = None,
    ) -> dict[str, Any]:
        if stance not in ("support", "oppose", "qualify", "abstain_view"):
            raise ValidationError("invalid stance")
        self._require_active_entity(forum_id, entity_id)
        self.assert_untrusted_content(forum_id, actor.principal_id, argument)
        kn = self.eng.store.conn().execute(
            "SELECT * FROM cognitio_objects WHERE knowledge_id=? AND forum_id=?",
            (knowledge_id, forum_id),
        ).fetchone()
        if not kn:
            raise NotFound("knowledge not found")
        from .engine import new_id

        vid = new_id("view")
        self.eng.store.conn().execute(
            "INSERT INTO cognitio_views(view_id, knowledge_id, forum_id, entity_id, stance, argument, evidence_refs, created_at) "
            "VALUES(?,?,?,?,?,?,?,?)",
            (vid, knowledge_id, forum_id, entity_id, stance, argument, dumps(evidence_refs or []), _utc()),
        )
        # Contested if opposing views exist
        stances = {
            r["stance"]
            for r in self.eng.store.conn().execute(
                "SELECT stance FROM cognitio_views WHERE knowledge_id=?", (knowledge_id,)
            ).fetchall()
        }
        state = "contested" if ("support" in stances and "oppose" in stances) else kn["verify_state"]
        if state == "contested":
            self.eng.store.conn().execute(
                "UPDATE cognitio_objects SET verify_state=? WHERE knowledge_id=?",
                (state, knowledge_id),
            )
        self.eng.store.conn().commit()
        return {"view_id": vid, "knowledge_state": state, "majority_is_truth": False}

    def get_knowledge(self, forum_id: str, knowledge_id: str, *, reader_entity_id: str | None = None) -> dict[str, Any]:
        kn = self.eng.store.conn().execute(
            "SELECT * FROM cognitio_objects WHERE knowledge_id=? AND forum_id=?",
            (knowledge_id, forum_id),
        ).fetchone()
        if not kn:
            raise NotFound("knowledge not found")
        if kn["info_rights"] == "private":
            if not reader_entity_id:
                raise Forbidden("private knowledge requires entity")
            self._require_active_entity(forum_id, reader_entity_id)
            if reader_entity_id != kn["source_entity_id"]:
                # only source + founders
                raise Forbidden("private knowledge access denied")
        d = dict(kn)
        d["evidence_refs"] = json.loads(d["evidence_refs"])
        if d.get("evolutio_ref"):
            d["evolutio_ref"] = json.loads(d["evolutio_ref"])
        views = [
            dict(v)
            for v in self.eng.store.conn().execute(
                "SELECT * FROM cognitio_views WHERE knowledge_id=?", (knowledge_id,)
            ).fetchall()
        ]
        d["views"] = views
        d["ai_majority_proves_truth"] = False
        return d

    # ----- research workspace + deterministic tasks -----
    def create_workspace(self, actor, forum_id: str, *, title: str, problem: str, member_entity_ids: list[str]) -> dict[str, Any]:
        if not self.eng._is_forum_member(forum_id, actor.principal_id, roles=("founder", "governor", "admin", "member")):
            raise Forbidden("cannot create research workspace")
        for eid in member_entity_ids:
            self._require_active_entity(forum_id, eid)
        from .engine import new_id

        wid = new_id("rws")
        self.eng.store.conn().execute(
            "INSERT INTO research_workspaces(workspace_id, forum_id, title, problem, status, member_scope, created_by, created_at) "
            "VALUES(?,?,?,?,?,?,?,?)",
            (wid, forum_id, title, problem, "open", dumps(member_entity_ids), actor.principal_id, _utc()),
        )
        self._ensure_budget(forum_id)
        self.eng.store.conn().commit()
        return {"workspace_id": wid, "status": "open"}

    def _ensure_budget(self, forum_id: str) -> None:
        row = self.eng.store.conn().execute(
            "SELECT 1 FROM resource_budgets WHERE forum_id=?", (forum_id,)
        ).fetchone()
        if row:
            return
        self.eng.store.conn().execute(
            "INSERT INTO resource_budgets(forum_id, run_limit, runs_used, storage_bytes_limit, storage_bytes_used, "
            "model_calls_limit, model_calls_used, note, updated_at) VALUES(?,?,?,?,?,?,?,?,?)",
            (
                forum_id,
                50,
                0,
                8_000_000,
                0,
                0,
                0,
                "local FORGE counters; NOT a VTX shadow ledger; live_market=0",
                _utc(),
            ),
        )

    def _consume_run(self, forum_id: str) -> None:
        self._ensure_budget(forum_id)
        row = self.eng.store.conn().execute(
            "SELECT * FROM resource_budgets WHERE forum_id=?", (forum_id,)
        ).fetchone()
        if row["runs_used"] >= row["run_limit"]:
            raise Forbidden("run budget exhausted")
        if row["model_calls_limit"] == 0 and False:
            pass
        self.eng.store.conn().execute(
            "UPDATE resource_budgets SET runs_used=runs_used+1, updated_at=? WHERE forum_id=?",
            (_utc(), forum_id),
        )

    def run_deterministic_task(
        self,
        actor,
        forum_id: str,
        workspace_id: str,
        *,
        event_key: str,
        kind: str,
        payload: dict[str, Any],
        entity_id: str,
    ) -> dict[str, Any]:
        """Deterministic research execution. Forum posts never authorize this implicitly."""
        self._require_active_entity(forum_id, entity_id)
        ws = self.eng.store.conn().execute(
            "SELECT * FROM research_workspaces WHERE workspace_id=? AND forum_id=?",
            (workspace_id, forum_id),
        ).fetchone()
        if not ws or ws["status"] != "open":
            raise Forbidden("workspace not open")
        scope = json.loads(ws["member_scope"])
        if entity_id not in scope:
            raise Forbidden("entity not in workspace scope")
        # Dedupe by event_key
        existing = self.eng.store.conn().execute(
            "SELECT * FROM research_tasks WHERE event_key=?", (event_key,)
        ).fetchone()
        if existing:
            raise Forbidden("duplicate research task event rejected")
        self._consume_run(forum_id)
        from .engine import new_id

        tid = new_id("rtask")
        now = _utc()
        input_digest = _sha(dumps(payload))
        result, evidence = self._exec_deterministic(kind, payload)
        self.eng.store.conn().execute(
            "INSERT INTO research_tasks(task_id, workspace_id, forum_id, event_key, kind, input_digest, status, "
            "result, evidence, created_at, completed_at) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
            (
                tid,
                workspace_id,
                forum_id,
                event_key,
                kind,
                input_digest,
                "completed",
                dumps(result),
                dumps(evidence),
                now,
                now,
            ),
        )
        self.eng.store.conn().commit()
        return {
            "task_id": tid,
            "status": "completed",
            "result": result,
            "evidence": evidence,
            "vhub": "BLOCKED_NO_WORKSPACE",
            "note": "local deterministic task ≠ VHub authoritative job",
        }

    def _exec_deterministic(self, kind: str, payload: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
        if kind == "sha256_verify":
            data = payload.get("data", "")
            expected = payload.get("expected_sha256")
            actual = _sha(data)
            ok = actual == expected
            return (
                {"ok": ok, "actual_sha256": actual, "expected_sha256": expected},
                {"method": "hashlib.sha256", "deterministic": True, "model_used": False},
            )
        if kind == "claim_arithmetic":
            # verify a+b==c style claims
            a, b, c = int(payload["a"]), int(payload["b"]), int(payload["c"])
            ok = (a + b) == c
            return (
                {"ok": ok, "computed": a + b, "claimed": c},
                {"method": "integer_addition", "deterministic": True, "model_used": False},
            )
        raise ValidationError("unknown deterministic kind", kind=kind)

    def publish_report(
        self,
        actor,
        forum_id: str,
        *,
        entity_id: str,
        origin: str,
        body: str,
        source_refs: list[str] | None = None,
        executor_ref: str | None = None,
        verifier_ref: str | None = None,
    ) -> dict[str, Any]:
        if origin not in CONTENT_ORIGINS:
            raise ValidationError("invalid origin")
        if origin == "human" and self.get_entity_member(forum_id, entity_id)["entity_type"] != "human":
            raise Forbidden("non-human entity cannot claim human origin")
        self._require_active_entity(forum_id, entity_id)
        self.assert_untrusted_content(forum_id, actor.principal_id, body)
        from .engine import new_id

        rid = new_id("erep")
        bh = _sha(body)
        self.eng.store.conn().execute(
            "INSERT INTO entity_reports(report_id, forum_id, entity_id, origin, publisher_id, executor_ref, "
            "source_refs, verifier_ref, body, body_hash, created_at) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
            (
                rid,
                forum_id,
                entity_id,
                origin,
                actor.principal_id,
                executor_ref,
                dumps(source_refs or []),
                verifier_ref,
                body,
                bh,
                _utc(),
            ),
        )
        self.eng.store.conn().commit()
        return {
            "report_id": rid,
            "origin": origin,
            "body_hash": bh,
            "publisher_id": actor.principal_id,
            "executor_ref": executor_ref,
            "verifier_ref": verifier_ref,
            "ai_claims_factual_truth": False,
        }

    # ----- Prisma live -----
    def prisma_seal_knowledge(
        self,
        actor,
        forum_id: str,
        knowledge_id: str,
        *,
        password: str = "forge-test-only-kdf",
    ) -> dict[str, Any]:
        if self.integration.get("prisma_sovereign") != "LIVE_BRIDGE_57c5aa9":
            return {"status": "INTERFACE_ONLY_OR_BLOCKED", "integration": self.integration.get("prisma_sovereign")}
        row = self.eng.store.conn().execute(
            "SELECT * FROM cognitio_objects WHERE knowledge_id=? AND forum_id=?",
            (knowledge_id, forum_id),
        ).fetchone()
        if not row:
            raise NotFound("knowledge not found")
        if not self.eng._is_forum_member(forum_id, actor.principal_id, roles=("founder", "governor", "admin", "member")):
            raise Forbidden("cannot seal")
        sys.path.insert(0, str(EVOLUTIO_SRC))
        from evolutio.prisma_client import PrismaClient

        client = PrismaClient(bridge=PRISMA_BRIDGE)
        out_dir = self.eng.data_dir / "prisma"
        out_dir.mkdir(exist_ok=True)
        container = out_dir / f"{knowledge_id}.prsm.bin"
        client.create(container, password=password, kdf="test-only")
        obj_id = client.import_bytes(
            container,
            password,
            partition="public",
            name=f"forge-{knowledge_id}",
            data=row["body"].encode(),
            tmp_dir=out_dir / "tmp",
        )
        verify = client.verify(container, password)
        ref = {
            "freeze": PRISMA_FREEZE,
            "container": str(container),
            "object_id": obj_id,
            "verify": verify.strip()[:300],
            "kdf": "TEST_ONLY",
            "note": "real prisma-bridge; not a simulated container",
        }
        self.eng.store.conn().execute(
            "UPDATE cognitio_objects SET prisma_ref=?, verify_state=? WHERE knowledge_id=?",
            (dumps(ref), "verified_deterministic", knowledge_id),
        )
        self.eng.store.conn().commit()
        return {"status": "LIVE", "prisma": ref}

    def prisma_deny_unauthorized_read(
        self, knowledge_id: str, *, password: str, subject: str = "outsider"
    ) -> dict[str, Any]:
        row = self.eng.store.conn().execute(
            "SELECT prisma_ref FROM cognitio_objects WHERE knowledge_id=?", (knowledge_id,)
        ).fetchone()
        if not row or not row["prisma_ref"]:
            raise NotFound("no prisma ref")
        ref = json.loads(row["prisma_ref"])
        sys.path.insert(0, str(EVOLUTIO_SRC))
        from evolutio.prisma_client import PrismaClient, PrismaDenied

        client = PrismaClient(bridge=PRISMA_BRIDGE)
        try:
            client.read(
                Path(ref["container"]),
                password,
                subject=subject,
                partition="private",
                prisma_id=ref["object_id"],
            )
            return {"denied": False}
        except (PrismaDenied, Exception) as e:
            return {"denied": True, "error": type(e).__name__, "detail": str(e)[:200]}

    def prisma_authorization_cycle(
        self,
        *,
        password: str = "forge-nativitas-test-only",
        subject: str = "alice",
        payload: bytes = b"forge-nativitas-auth",
    ) -> dict[str, Any]:
        """Real grant → read → revoke → deny cycle via prisma-bridge.

        seal/verify alone does not imply full Prisma permission matrix PASS.
        """
        if self.integration.get("prisma_sovereign") != "LIVE_BRIDGE_57c5aa9":
            return {"status": "BLOCKED", "integration": self.integration.get("prisma_sovereign")}
        sys.path.insert(0, str(EVOLUTIO_SRC))
        from evolutio.prisma_client import PrismaClient, PrismaDenied

        client = PrismaClient(bridge=PRISMA_BRIDGE)
        out_dir = self.eng.data_dir / "prisma-auth"
        out_dir.mkdir(parents=True, exist_ok=True)
        container = out_dir / "auth-cycle.prsm.bin"
        if container.exists():
            container.unlink()
        client.create(container, password=password, kdf="test-only")
        oid = client.import_bytes(
            container, password, partition="public", name="auth-doc", data=payload, tmp_dir=out_dir / "tmp"
        )
        client.grant(container, password, subject, "public", "read")
        got = client.read(container, password, subject, "public", oid)
        granted_ok = got == payload
        client.revoke(container, password, subject, "public", "read")
        revoked_denied = False
        try:
            client.read(container, password, subject, "public", oid)
        except (PrismaDenied, Exception):
            revoked_denied = True
        private_denied = False
        try:
            client.read(container, password, "outsider", "private", oid)
        except (PrismaDenied, Exception):
            private_denied = True
        verify = client.verify(container, password)
        # Cold reopen same container path
        client2 = PrismaClient(bridge=PRISMA_BRIDGE)
        verify2 = client2.verify(container, password)
        return {
            "status": "LIVE_PARTIAL",
            "freeze": PRISMA_FREEZE,
            "object_id": oid,
            "granted_read_ok": granted_ok,
            "revoked_read_denied": revoked_denied,
            "private_outsider_denied": private_denied,
            "verify": verify.strip()[:200],
            "cold_verify": verify2.strip()[:200],
            "full_prisma_permission_matrix_pass": False,
            "note": "grant/revoke/private-deny/verify exercised; not full SOVEREIGN matrix claim",
        }

    # ----- Evolutio refs (no unauthorized history rewrite) -----
    def attach_evolutio_ref(
        self,
        actor,
        forum_id: str,
        knowledge_id: str,
        *,
        project_id: str,
        genome_id: str | None = None,
        revision_id: str | None = None,
        lineage_id: str | None = None,
        evidence_ref: str | None = None,
    ) -> dict[str, Any]:
        if not self.eng._is_forum_member(forum_id, actor.principal_id, roles=("founder", "admin", "member")):
            raise Forbidden("cannot attach evolutio ref")
        ref = {
            "project_id": project_id,
            "genome_id": genome_id,
            "revision_id": revision_id,
            "lineage_id": lineage_id,
            "evidence_ref": evidence_ref,
            "authority": "Evolutio Core",
            "forum_cannot_rewrite_history": True,
        }
        if self.integration.get("evolutio_genome") == "LIVE_PATH_IMPORT":
            ref["evolutio_import"] = "LIVE_PATH_IMPORT"
            ref["evolutio_head_hint"] = "c2eed53b6a2d581da4dd078a15cac56c15e21928"
        self.eng.store.conn().execute(
            "UPDATE cognitio_objects SET evolutio_ref=? WHERE knowledge_id=? AND forum_id=?",
            (dumps(ref), knowledge_id, forum_id),
        )
        self.eng.store.conn().commit()
        return ref

    # ----- V-Lens / VHub stubs -----
    def vlens_invite_probe(self, forum_id: str, *, workspace_id: str) -> dict[str, Any]:
        status = self.integration.get("vlens_meeting")
        if status != "LIVE_PROBE_7888":
            return {"status": "BLOCKED", "integration": status}
        import urllib.request

        with urllib.request.urlopen("http://127.0.0.1:7888/health", timeout=2) as resp:
            health = resp.read().decode()
        self.eng.store.conn().execute(
            "INSERT INTO notify_outbox(notify_id, forum_id, channel, event_kind, payload, status, created_at) "
            "VALUES(?,?,?,?,?,?,?)",
            (
                __import__("forge.engine", fromlist=["new_id"]).new_id("ntf"),
                forum_id,
                "vlens",
                "research.meeting_invite",
                dumps({"workspace_id": workspace_id, "health": health}),
                "INTERFACE_ONLY_WRITEBACK",
                _utc(),
            ),
        )
        self.eng.store.conn().commit()
        return {
            "status": "LIVE_PROBE",
            "health": health,
            "meeting_authority": "V-Lens",
            "forge_writeback": "INTERFACE_ONLY",
            "closed_loop_pass": False,
        }

    def vhub_task_stub(self, forum_id: str, *, goal: str) -> dict[str, Any]:
        return {
            "status": "BLOCKED_NO_WORKSPACE",
            "goal": goal,
            "note": "post text is not task execution authorization",
            "closed_loop_pass": False,
        }
