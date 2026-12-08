"""SQLite persistence for FORGE forums, membership, boards, topics, posts, audit."""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any


SCHEMA = """
CREATE TABLE IF NOT EXISTS forums (
  forum_id TEXT PRIMARY KEY,
  domain_id TEXT NOT NULL UNIQUE,
  name TEXT NOT NULL,
  purpose TEXT NOT NULL,
  forum_kind TEXT NOT NULL,
  visibility TEXT NOT NULL,
  governance_mode TEXT NOT NULL,
  admission TEXT NOT NULL,
  duration TEXT NOT NULL,
  creator_id TEXT NOT NULL,
  governance_subject TEXT NOT NULL,
  charter_version INTEGER NOT NULL,
  content_key_hash TEXT NOT NULL,
  service_addr TEXT NOT NULL,
  budget_ref TEXT,
  status TEXT NOT NULL,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS forum_charters (
  forum_id TEXT NOT NULL,
  version INTEGER NOT NULL,
  body TEXT NOT NULL,
  signature TEXT NOT NULL,
  authored_by TEXT NOT NULL,
  created_at TEXT NOT NULL,
  PRIMARY KEY (forum_id, version)
);
CREATE TABLE IF NOT EXISTS forum_members (
  membership_id TEXT PRIMARY KEY,
  forum_id TEXT NOT NULL,
  principal_id TEXT NOT NULL,
  role TEXT NOT NULL,
  status TEXT NOT NULL,
  created_at TEXT NOT NULL,
  revoked_at TEXT,
  UNIQUE(forum_id, principal_id)
);
CREATE TABLE IF NOT EXISTS forum_join_requests (
  request_id TEXT PRIMARY KEY,
  forum_id TEXT NOT NULL,
  principal_id TEXT NOT NULL,
  status TEXT NOT NULL,
  created_at TEXT NOT NULL,
  decided_at TEXT,
  decided_by TEXT
);
CREATE TABLE IF NOT EXISTS forum_credentials (
  credential_id TEXT PRIMARY KEY,
  forum_id TEXT NOT NULL,
  principal_id TEXT NOT NULL,
  token_hash TEXT NOT NULL,
  generation INTEGER NOT NULL,
  status TEXT NOT NULL,
  issued_at TEXT NOT NULL,
  revoked_at TEXT
);
CREATE TABLE IF NOT EXISTS boards (
  board_id TEXT PRIMARY KEY,
  forum_id TEXT NOT NULL,
  name TEXT NOT NULL,
  visibility TEXT NOT NULL,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS topics (
  topic_id TEXT PRIMARY KEY,
  forum_id TEXT NOT NULL,
  board_id TEXT NOT NULL,
  title TEXT NOT NULL,
  author_id TEXT NOT NULL,
  status TEXT NOT NULL,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS posts (
  post_id TEXT PRIMARY KEY,
  forum_id TEXT NOT NULL,
  topic_id TEXT NOT NULL,
  author_id TEXT NOT NULL,
  parent_post_id TEXT,
  revision INTEGER NOT NULL,
  sealed_body TEXT NOT NULL,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS post_revisions (
  post_id TEXT NOT NULL,
  revision INTEGER NOT NULL,
  sealed_body TEXT NOT NULL,
  authored_by TEXT NOT NULL,
  created_at TEXT NOT NULL,
  PRIMARY KEY (post_id, revision)
);
CREATE TABLE IF NOT EXISTS audit (
  audit_id TEXT PRIMARY KEY,
  forum_id TEXT,
  kind TEXT NOT NULL,
  actor_id TEXT,
  detail TEXT NOT NULL,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS key_sessions (
  forum_id TEXT PRIMARY KEY,
  note TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS proposals (
  proposal_id TEXT PRIMARY KEY,
  forum_id TEXT NOT NULL,
  kind TEXT NOT NULL,
  body TEXT NOT NULL,
  body_hash TEXT NOT NULL,
  charter_version INTEGER NOT NULL,
  proposer_id TEXT NOT NULL,
  decision_rule TEXT NOT NULL,
  quorum REAL NOT NULL,
  pass_ratio REAL NOT NULL,
  deadline_at TEXT NOT NULL,
  voter_snapshot TEXT NOT NULL,
  status TEXT NOT NULL,
  created_at TEXT NOT NULL,
  closed_at TEXT
);
CREATE TABLE IF NOT EXISTS votes (
  vote_id TEXT PRIMARY KEY,
  proposal_id TEXT NOT NULL,
  principal_id TEXT NOT NULL,
  choice TEXT NOT NULL,
  created_at TEXT NOT NULL,
  withdrawn_at TEXT,
  UNIQUE(proposal_id, principal_id)
);
CREATE TABLE IF NOT EXISTS resolutions (
  resolution_id TEXT PRIMARY KEY,
  proposal_id TEXT NOT NULL UNIQUE,
  forum_id TEXT NOT NULL,
  charter_version INTEGER NOT NULL,
  tally TEXT NOT NULL,
  status TEXT NOT NULL,
  execution_status TEXT NOT NULL,
  execution_evidence TEXT,
  created_at TEXT NOT NULL,
  executed_at TEXT
);
CREATE TABLE IF NOT EXISTS delegations (
  delegation_id TEXT PRIMARY KEY,
  forum_id TEXT NOT NULL,
  grantor_id TEXT NOT NULL,
  grantee_id TEXT NOT NULL,
  scope TEXT NOT NULL,
  expires_at TEXT,
  status TEXT NOT NULL,
  created_at TEXT NOT NULL,
  revoked_at TEXT
);
CREATE TABLE IF NOT EXISTS content_actions (
  action_id TEXT PRIMARY KEY,
  forum_id TEXT NOT NULL,
  target_type TEXT NOT NULL,
  target_id TEXT NOT NULL,
  action TEXT NOT NULL,
  actor_id TEXT NOT NULL,
  reason TEXT,
  status TEXT NOT NULL,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS appeals (
  appeal_id TEXT PRIMARY KEY,
  forum_id TEXT NOT NULL,
  action_id TEXT NOT NULL,
  appellant_id TEXT NOT NULL,
  reason TEXT NOT NULL,
  status TEXT NOT NULL,
  created_at TEXT NOT NULL,
  decided_at TEXT,
  decided_by TEXT,
  decision TEXT
);
CREATE TABLE IF NOT EXISTS notify_outbox (
  notify_id TEXT PRIMARY KEY,
  forum_id TEXT NOT NULL,
  channel TEXT NOT NULL,
  event_kind TEXT NOT NULL,
  payload TEXT NOT NULL,
  status TEXT NOT NULL,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS forum_relations (
  relation_id TEXT PRIMARY KEY,
  forum_id TEXT NOT NULL,
  peer_forum_id TEXT NOT NULL,
  peer_domain_id TEXT NOT NULL,
  relation_kind TEXT NOT NULL,
  treaty_id TEXT,
  status TEXT NOT NULL,
  terms TEXT NOT NULL,
  approval_evidence TEXT,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  revoked_at TEXT,
  UNIQUE(forum_id, peer_forum_id)
);
CREATE TABLE IF NOT EXISTS content_citations (
  citation_id TEXT PRIMARY KEY,
  forum_id TEXT NOT NULL,
  source_forum_id TEXT NOT NULL,
  source_content_id TEXT NOT NULL,
  source_version INTEGER NOT NULL,
  mode TEXT NOT NULL,
  integrity_sha256 TEXT NOT NULL,
  auth_scope TEXT NOT NULL,
  relation_id TEXT,
  created_at TEXT NOT NULL,
  created_by TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS joint_topics (
  joint_topic_id TEXT PRIMARY KEY,
  relation_id TEXT NOT NULL,
  title TEXT NOT NULL,
  owner_forum_id TEXT NOT NULL,
  peer_forum_id TEXT NOT NULL,
  access_scope TEXT NOT NULL,
  status TEXT NOT NULL,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS joint_posts (
  joint_post_id TEXT PRIMARY KEY,
  joint_topic_id TEXT NOT NULL,
  author_forum_id TEXT NOT NULL,
  author_id TEXT NOT NULL,
  body_hash TEXT NOT NULL,
  sealed_body TEXT NOT NULL,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS fed_events (
  event_id TEXT PRIMARY KEY,
  forum_id TEXT NOT NULL,
  peer_forum_id TEXT,
  treaty_id TEXT,
  event_kind TEXT NOT NULL,
  payload TEXT NOT NULL,
  payload_digest TEXT NOT NULL,
  status TEXT NOT NULL,
  created_at TEXT NOT NULL,
  delivered_at TEXT,
  ack_stage TEXT
);
CREATE TABLE IF NOT EXISTS sba_gates (
  forum_id TEXT PRIMARY KEY,
  outbound_open INTEGER NOT NULL,
  inbound_open INTEGER NOT NULL,
  allowed_peers TEXT NOT NULL,
  note TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  bridge_status TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS fed_credentials (
  credential_id TEXT PRIMARY KEY,
  relation_id TEXT NOT NULL,
  forum_id TEXT NOT NULL,
  token_hash TEXT NOT NULL,
  status TEXT NOT NULL,
  issued_at TEXT NOT NULL,
  revoked_at TEXT
);
CREATE TABLE IF NOT EXISTS entities (
  entity_id TEXT PRIMARY KEY,
  entity_type TEXT NOT NULL,
  display_name TEXT NOT NULL,
  controller_ref TEXT,
  capability_claim TEXT NOT NULL,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS entity_members (
  member_id TEXT PRIMARY KEY,
  entity_id TEXT NOT NULL,
  forum_id TEXT NOT NULL,
  domain_id TEXT NOT NULL,
  entity_type TEXT NOT NULL,
  controller_ref TEXT,
  role TEXT NOT NULL,
  capability_claim TEXT NOT NULL,
  status TEXT NOT NULL,
  expires_at TEXT,
  created_at TEXT NOT NULL,
  revoked_at TEXT,
  UNIQUE(entity_id, forum_id)
);
CREATE TABLE IF NOT EXISTS cognitio_objects (
  knowledge_id TEXT PRIMARY KEY,
  forum_id TEXT NOT NULL,
  source_entity_id TEXT NOT NULL,
  source_member_id TEXT,
  title TEXT NOT NULL,
  body TEXT NOT NULL,
  version INTEGER NOT NULL,
  evidence_refs TEXT NOT NULL,
  scope TEXT NOT NULL,
  verify_state TEXT NOT NULL,
  info_rights TEXT NOT NULL,
  expires_at TEXT,
  prisma_ref TEXT,
  evolutio_ref TEXT,
  parent_knowledge_id TEXT,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS cognitio_views (
  view_id TEXT PRIMARY KEY,
  knowledge_id TEXT NOT NULL,
  forum_id TEXT NOT NULL,
  entity_id TEXT NOT NULL,
  stance TEXT NOT NULL,
  argument TEXT NOT NULL,
  evidence_refs TEXT NOT NULL,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS research_workspaces (
  workspace_id TEXT PRIMARY KEY,
  forum_id TEXT NOT NULL,
  title TEXT NOT NULL,
  problem TEXT NOT NULL,
  status TEXT NOT NULL,
  member_scope TEXT NOT NULL,
  created_by TEXT NOT NULL,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS research_tasks (
  task_id TEXT PRIMARY KEY,
  workspace_id TEXT NOT NULL,
  forum_id TEXT NOT NULL,
  event_key TEXT NOT NULL UNIQUE,
  kind TEXT NOT NULL,
  input_digest TEXT NOT NULL,
  status TEXT NOT NULL,
  result TEXT,
  evidence TEXT,
  created_at TEXT NOT NULL,
  completed_at TEXT
);
CREATE TABLE IF NOT EXISTS entity_reports (
  report_id TEXT PRIMARY KEY,
  forum_id TEXT NOT NULL,
  entity_id TEXT NOT NULL,
  origin TEXT NOT NULL,
  publisher_id TEXT NOT NULL,
  executor_ref TEXT,
  source_refs TEXT NOT NULL,
  verifier_ref TEXT,
  body TEXT NOT NULL,
  body_hash TEXT NOT NULL,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS resource_budgets (
  forum_id TEXT PRIMARY KEY,
  run_limit INTEGER NOT NULL,
  runs_used INTEGER NOT NULL,
  storage_bytes_limit INTEGER NOT NULL,
  storage_bytes_used INTEGER NOT NULL,
  model_calls_limit INTEGER NOT NULL,
  model_calls_used INTEGER NOT NULL,
  note TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS injection_denials (
  denial_id TEXT PRIMARY KEY,
  forum_id TEXT NOT NULL,
  actor_id TEXT,
  reason TEXT NOT NULL,
  snippet TEXT NOT NULL,
  created_at TEXT NOT NULL
);
"""


class ForumStore:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(str(self.path))
        self._conn.row_factory = sqlite3.Row
        self._conn.executescript(SCHEMA)
        self._conn.commit()

    def conn(self) -> sqlite3.Connection:
        return self._conn

    def close(self) -> None:
        self._conn.close()

    @staticmethod
    def dumps(obj: Any) -> str:
        return json.dumps(obj, ensure_ascii=False, sort_keys=True)

    @staticmethod
    def loads(text: str) -> Any:
        return json.loads(text)
