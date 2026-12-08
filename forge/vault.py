"""Per-forum key namespaces. Plaintext content keys returned once; only hashes retained.

Does not claim hardware HSM. Reuses V-Vault *pattern* (isolated namespaces), not MedCore vault.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import secrets
from typing import Any


def new_key_material() -> bytes:
    return secrets.token_bytes(32)


def key_fingerprint(key: bytes) -> str:
    return hashlib.sha256(key).hexdigest()


def wrap_payload(key: bytes, plaintext: str) -> dict[str, Any]:
    """Authenticated encrypt via HMAC-SHA256 + XOR stream (stdlib-only; Phase1 host).

    Honest: this is a host prototype seal for isolation tests, not a production AEAD suite.
    Seal algorithm label is recorded so Phase2+ can migrate to real AES-GCM without silent swap.
    """
    nonce = secrets.token_bytes(16)
    pt = plaintext.encode("utf-8")
    stream = _stream(key, nonce, len(pt))
    ct = bytes(a ^ b for a, b in zip(pt, stream))
    mac = hmac.new(key, nonce + ct, hashlib.sha256).hexdigest()
    return {
        "alg": "forge-seal/v0-hmac-xor",
        "nonce": nonce.hex(),
        "ciphertext": ct.hex(),
        "mac": mac,
    }


def unwrap_payload(key: bytes, blob: dict[str, Any]) -> str:
    if blob.get("alg") != "forge-seal/v0-hmac-xor":
        raise ValueError("unsupported seal algorithm")
    nonce = bytes.fromhex(blob["nonce"])
    ct = bytes.fromhex(blob["ciphertext"])
    mac = hmac.new(key, nonce + ct, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(mac, blob["mac"]):
        raise PermissionError("mac_failed")
    stream = _stream(key, nonce, len(ct))
    pt = bytes(a ^ b for a, b in zip(ct, stream))
    return pt.decode("utf-8")


def _stream(key: bytes, nonce: bytes, length: int) -> bytes:
    out = bytearray()
    counter = 0
    while len(out) < length:
        block = hmac.new(key, nonce + counter.to_bytes(8, "big"), hashlib.sha256).digest()
        out.extend(block)
        counter += 1
    return bytes(out[:length])


def dumps(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
