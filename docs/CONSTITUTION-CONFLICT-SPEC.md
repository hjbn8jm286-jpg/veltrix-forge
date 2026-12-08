# Constitution Conflict Spec

## Conflict classes

1. Founder-decide vs joint majority on cooperation — each forum applies **local** rule; peer must still approve under its own mode.
2. Old charter approval vs new charter limits — execute checks charter_version drift (Host G4).
3. Local resolution vs remote treaty — sensitive ops require confirmed active treaty version (`treaty_fsm.sensitive_op_allowed`).
4. Delegation vs owner authority — scopes cannot exceed allow-list; grantor must be founder/governor/admin.

## Safe reject semantics

Prefer **fail-closed** over choosing the looser rule. No automatic privilege union across forums.
