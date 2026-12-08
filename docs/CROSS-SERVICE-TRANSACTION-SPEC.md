# Cross-Service Transaction Spec

## Boundaries

| Layer | Atomicity | Rollback |
|---|---|---|
| SQLite FORGE store | Yes — `BEGIN IMMEDIATE` for close/execute | Yes |
| Prisma container seal/grant | Separate process/bridge | **No** automatic undo on SQLite rollback |
| VHub task create | External | **No** |
| V-Mail / notify | Best-effort | **No** |
| Federated Foedus resolution | Separate node store | Independent |

**Claim forbidden:** single-node SQLite transaction provides cross-service atomicity.

## Patterns studied

### Persistent operation ID

`probatio/outbox.py`: `op_id` PRIMARY KEY; duplicate enqueue is idempotent.

### Transactional outbox

Enqueue outbox row in same SQLite DB as business mutation (when side effect is required). Worker sends externally; marks `sent`. Crash → pending rows retry.

### Idempotent execute

Host `execute_resolution` uses conditional UPDATE `pending→executed`. Duplicate delivery of “please execute rid” cannot double-apply effects.

### Fault reconciliation

After crash: scan resolutions `pending` vs effects; scan outbox `pending`; never mark executed without effect in same txn (P2).

## Scheme notes

- **A (SQLite+IPC):** single authority store; outbox for external.
- **B (event log):** rebuildable projection; external still needs outbox.
- **C (Prisma index):** Prisma object seal is an external side effect at propose time — not rolled back by SQLite gov index rollback.
