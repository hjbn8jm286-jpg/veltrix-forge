# SECURITY-REPORT — FORGE Phase 2 CONSTITUTIO

## Covered adversarial paths (with real Forbidden failures)

| Attack | Result |
|--------|--------|
| Impersonate governor via outsider propose | Denied (not member) |
| Forge membership / cross-forum vote | Denied (snapshot / membership) |
| Malicious `grant_decrypt` proposal | Denied (FORBIDDEN_PROPOSAL_KINDS) |
| Duplicate vote | Denied |
| Expired vote | Denied at cast after deadline |
| Unauthorized charter revise (founder mode member) | Denied |
| Privilege escalation via forbidden scopes | Denied at delegate |
| Cross-forum permission leak (read/decrypt) | Denied |
| Concurrent / duplicate resolution exec | Second exec Denied; SQLite IMMEDIATE |
| Old charter drift at execute | Denied (reconfirm) |
| Revoked member revival via snapshot | Snapshot does not restore current rights |
| Unauthorized dissolve | Still requires founder + confirm on engine path |
| Partial write / crash | Rollback on execute exception; status consistency gate 22 |

## Explicit non-claims

- Not Native HSM.  
- Not cross-node Foedus soak.  
- Disk ~12GiB free remaining — no full Native clone.  
- `production_clearance=false`, `live_market=0`.
