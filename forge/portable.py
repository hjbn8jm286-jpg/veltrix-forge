"""Portable forum core boundaries for NATIVITAS 5A.

Does not rewrite forum business. Declares layer split and adapter contracts so
Host continues to run while a future VOS native adapter can bind the same core.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol


LAYER_MAP = {
    "forum_domain_core": "forge.engine.ForumEngine domain operations",
    "governance_rules": "forge.constitutio.ConstitutioService",
    "content_model": "boards/topics/posts + vault seal",
    "entity_participation": "forge.intelligentia.IntelligentiaService",
    "knowledge_evidence": "cognitio + prisma refs + research_tasks",
    "federation_diplomacy": "forge.foederatio.FoederatioService",
    "persistence_adapter": "forge.store.ForumStore (SQLite Host)",
    "host_service_adapter": "ForumEngine process-local API",
    "vos_native_adapter": "BLOCKED — awaiting CONVERGENTIA ABI/V-IPC",
    "ui_layer": "BLOCKED — native client not started in 5A",
}


class PersistenceAdapter(Protocol):
    def conn(self) -> Any: ...

    def close(self) -> None: ...


class IdentityAdapter(Protocol):
    def principal(self, principal_id: str, *, can_create_forum: bool = False) -> Any: ...


class NativeIpcAdapter(Protocol):
    """Future EL0 FORGE service surface. Not implemented in 5A."""

    def call(self, method: str, payload: dict[str, Any]) -> dict[str, Any]: ...


@dataclass(frozen=True)
class PortableCoreStatus:
    host_runtime: str = "LIVE"
    vos_native_adapter: str = "BLOCKED"
    native_ipc: str = "BLOCKED"
    native_gui: str = "BLOCKED"
    native_persistence: str = "BLOCKED"
    second_database: bool = False
    note: str = (
        "Host SQLite remains sole FORGE persistence in 5A; "
        "no conflicting second authority DB introduced"
    )


def portable_status() -> PortableCoreStatus:
    return PortableCoreStatus()


def layer_inventory() -> dict[str, str]:
    return dict(LAYER_MAP)
