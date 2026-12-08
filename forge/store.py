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
