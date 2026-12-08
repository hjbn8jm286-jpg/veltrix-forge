"""Treaty lifecycle model — mirrors FOEDUS semantics without reimplementing Foedus."""
from __future__ import annotations

from dataclasses import dataclass, replace


STATES = (
    "none",
    "proposed",
    "accepted",
    "approved",
    "signed",
    "active",
    "suspended",
    "expired",
    "revoked",
    "terminated",
)


@dataclass(frozen=True)
class Treaty:
    treaty_id: str
    version: int
    status: str
    party_a: str
    party_b: str
    terms_hash: str


class TreatyError(Exception):
    def __init__(self, code: str):
        self.code = code
        super().__init__(code)


def create(tid: str, a: str, b: str, terms_hash: str) -> Treaty:
    return Treaty(tid, 0, "proposed", a, b, terms_hash)


def transition(t: Treaty, action: str, *, actor_side: str, known_version: int | None = None) -> Treaty:
    """Fail-closed on version uncertainty for sensitive transitions."""
    if known_version is not None and known_version != t.version and action in (
        "sign",
        "activate",
        "update",
        "revoke",
        "terminate",
    ):
        raise TreatyError("version_uncertain_fail_closed")

    seq = {
        ("proposed", "accept"): "accepted",
        ("accepted", "approve"): "approved",
        ("approved", "sign"): "signed",
        ("signed", "activate"): "active",
        ("active", "suspend"): "suspended",
        ("suspended", "activate"): "active",
        ("active", "expire"): "expired",
        ("active", "revoke"): "revoked",
        ("active", "terminate"): "terminated",
        ("suspended", "terminate"): "terminated",
        ("active", "update"): "active",  # version bump
    }
    key = (t.status, action)
    if key not in seq:
        raise TreatyError(f"bad_transition:{t.status}->{action}")
    new_status = seq[key]
    ver = t.version + 1 if action == "update" else t.version
    if action == "activate" and t.version == 0:
        ver = 1
    if action == "sign" and t.version == 0:
        ver = 1
    return replace(t, status=new_status, version=ver)


def sensitive_op_allowed(t: Treaty | None, local_view_version: int | None) -> bool:
    """If current effective cross-domain auth cannot be confirmed → deny."""
    if t is None:
        return False
    if t.status != "active":
        return False
    if local_view_version is None or local_view_version != t.version:
        return False
    return True
