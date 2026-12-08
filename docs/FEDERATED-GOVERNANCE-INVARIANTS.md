# Federated Governance Invariants

| ID | Statement | Enforcement |
|---|---|---|
| XF0 | Forum cannot revise peer charter | model deny + no Host peer API |
| XF1 | Cooperation ≠ membership | activate_relation does not copy members |
| XF2 | Federation membership ≠ forum privilege expansion | separate admit required |
| XF3 | Governance ≠ decrypt | D1 + Prisma grant required |
| XF4 | Delegation ⊆ grantor authority / allowed scopes | DelegationGraph + Host scopes |
| XF5 | Revoked rights not restored via peer forum | per-forum membership |
| XF6 | Historical resolution ≠ fresh auth | `hist:`/`stale:` auth_ref denied |
| IF1 | Private existence hidden from non-members in discovery | discover + assert_private_absent |
