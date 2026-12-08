# MAXIMA Security Audit (Developer-side, Standby)

**Not a substitute for VERITAS independent acceptance.**

## Attacker model

Local/process adversary with SQL write access to forum DB, malicious members, cross-forum peers, concurrent closers, forged proposal bodies, injection posts, revoked entities, MAC bitflips.

## Paths reviewed

| Path | Finding | Status |
|------|---------|--------|
| Concurrent `close_and_resolve` | Pre-MAXIMA: non-IMMEDIATE close could race; UNIQUE might raise IntegrityError | **Hardened:** BEGIN IMMEDIATE + conditional UPDATE + IntegrityError→Forbidden |
| Concurrent `execute_resolution` | Duplicate execute | **Hardened:** UPDATE … WHERE execution_status='pending' |
| Proposal body swap | Hash mismatch blocks execute | Covered by adversarial test |
| Forbidden crypto proposals | Denied at create | Covered |
| Vault XOR-HMAC prototype | Bitflip/MAC fail | Covered; **debt:** not production AEAD (documented in vault.py) |
| Bot voting roles | Denied | Covered |
| Injection corpus | Denied + logged | Covered |
| Failed execute mid-effect | Status remains pending after rollback | Covered |
| Private discovery leak | Absent from catalog | Covered |

## Residual risks (honest)

1. Host seal `forge-seal/v0-hmac-xor` is a prototype — migrate under Scheme C / real AEAD before production_clearance.  
2. `founder_decide` defaults `force_founder_decide=None` → approve; callers must be explicit in UI/IPC.  
3. Prisma LIVE_PARTIAL ≠ full partition/matrix PASS.  
4. Native EL0/IPC/GUI still BLOCKED — no claim of native boundary enforcement.

## Quality bar

Defects found in this pass were concurrency/transaction hardenings, not greenfield features. Historical chapter gates remain authoritative for product claims.
