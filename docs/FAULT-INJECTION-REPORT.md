# Fault Injection Report

Suite: `tests/test_forge_probatio_fault.py` (+ MAXIMA apply-failure case).

| Injection | Method | Recovery observation |
|---|---|---|
| Process crash after close commit | subprocess `_exit(1)` after durable close | Single resolution retained; second close Forbidden |
| DB lock contention | raw `BEGIN IMMEDIATE` holder + concurrent closer | Second writer waits/errors; no silent double resolution |
| Object corruption | overwrite `body_hash` | Execute Forbidden; status stays `pending` |
| Auth revoke vs execute | revoke bob then bob execute | Forbidden; founder execute still once |
| Message duplicate | outbox same `op_id` twice | Single pending row; mark sent idempotent |
| Disk full (simulated) | BoomConn raises `OperationalError` on commit | Close aborts; after restore, exactly one successful close |
| Apply-effect failure | appoint nonexistent member (MAXIMA) | Execute raises; `execution_status` remains `pending` |

## Post-recovery invariants checked

- Legal resolution not lost after crash-after-commit.
- Illegal / corrupted resolution not executed.
- Duplicate ops do not duplicate side effects.
- Revoked principal cannot execute.
- Audit/resolution rows remain queryable after recovery paths.

## Limits

- True ENOSPC on a full physical volume not staged (simulated via commit failure proxy).
- Bit-rot beyond hash mismatch / Prisma MAC flip covered separately.
