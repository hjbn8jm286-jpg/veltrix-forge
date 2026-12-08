"""Bounded delegation authorization graph — cycle/recursion/double-count guards."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable


ALLOWED_SCOPES = frozenset(
    {"moderate_content", "approve_members", "manage_boards", "propose_governance"}
)
FORBIDDEN_SCOPES = frozenset({"read_private_content", "export_content_key"})


@dataclass(frozen=True)
class Edge:
    did: str
    forum_id: str
    grantor: str
    grantee: str
    scopes: frozenset[str]
    active: bool
    expires_at: int | None = None  # abstract tick; None = no expiry


class DelegationGraph:
    """Per-forum edges. Cross-forum edges are rejected (F-Cross)."""

    def __init__(self):
        self.edges: dict[str, Edge] = {}

    def add(self, e: Edge, *, now: int = 0) -> None:
        if e.scopes & FORBIDDEN_SCOPES:
            raise ValueError("D1_forbidden_scope")
        if not e.scopes.issubset(ALLOWED_SCOPES):
            raise ValueError("invalid_scope")
        # no self-delegation of governance that creates instant cycle of authority accounting
        if e.grantor == e.grantee:
            raise ValueError("self_delegate")
        if e.expires_at is not None and e.expires_at <= now:
            raise ValueError("already_expired")
        # detect cycle grantor→…→grantor within same forum among active edges
        if e.active and self._would_cycle(e.forum_id, e.grantor, e.grantee):
            raise ValueError("cycle")
        self.edges[e.did] = e

    def revoke(self, did: str) -> None:
        e = self.edges[did]
        self.edges[did] = Edge(
            did=e.did,
            forum_id=e.forum_id,
            grantor=e.grantor,
            grantee=e.grantee,
            scopes=e.scopes,
            active=False,
            expires_at=e.expires_at,
        )

    def _would_cycle(self, forum_id: str, grantor: str, grantee: str) -> bool:
        # If grantee (transitively) already delegates back to grantor
        seen = set()
        stack = [grantee]
        while stack:
            cur = stack.pop()
            if cur == grantor:
                return True
            if cur in seen:
                continue
            seen.add(cur)
            for e in self.edges.values():
                if e.active and e.forum_id == forum_id and e.grantor == cur:
                    stack.append(e.grantee)
        return False

    def effective_scopes(self, forum_id: str, principal: str, *, now: int = 0) -> frozenset[str]:
        """Union of active non-expired scopes — counted once (no double-count)."""
        scopes: set[str] = set()
        for e in self.edges.values():
            if not e.active or e.forum_id != forum_id or e.grantee != principal:
                continue
            if e.expires_at is not None and e.expires_at <= now:
                continue
            scopes |= set(e.scopes)
        return frozenset(scopes)

    def has_scope(self, forum_id: str, principal: str, scope: str, *, now: int = 0) -> bool:
        return scope in self.effective_scopes(forum_id, principal, now=now)

    def cross_forum_edges(self) -> list[Edge]:
        # Structural invariant helper: all edges are single-forum by construction
        return []

    def active_count(self, forum_id: str) -> int:
        return sum(1 for e in self.edges.values() if e.active and e.forum_id == forum_id)
