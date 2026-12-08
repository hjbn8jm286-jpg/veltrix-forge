# Resolution Transaction

## Objects

- `resolution_id` bound to proposal, charter_version, tally, status, execution_status, evidence.  
- Passed ≠ executed. Static PASS without side-effects is rejected by execute gate.

## Atomic execute (`BEGIN IMMEDIATE`)

1. Load resolution; require `status=passed` and `execution_status≠executed`.  
2. Verify executor still authorized.  
3. Verify body_hash.  
4. Apply effect (board, role, charter, mode, …).  
5. Write `execution_status=executed` + evidence + audit.  
6. Commit; on any error rollback.

## Outcomes

success | fail (rollback) | duplicate rejected | auth expired | charter drift | concurrent conflict (SQLite IMMEDIATE).

Idempotency: second execute raises Forbidden; no duplicate side-effects.
