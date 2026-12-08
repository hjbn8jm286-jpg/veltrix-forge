# Revocation Propagation Report

| Revocation | Effect |
|---|---|
| Member revoke | execute auth fails (model + Host) |
| Delegation revoke | `_has_scope` false |
| Treaty revoke | sensitive_op_allowed false |
| Relation revoke | status=revoked; no membership to undo |
| Partition then old auth | remote auth execute denied until heal + live auth |

**Limit:** cannot retract already disclosed plaintext / offline copies.
