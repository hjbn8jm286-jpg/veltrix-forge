# Linearizability Report (PROBATIO)

## Critical operations & linearization points

| Operation | Linearization point | Mechanism |
|---|---|---|
| `close_and_resolve` | Successful `UPDATE proposals SET status=? WHERE … AND status='open'` with `rowcount=1`, then insert resolution, then `COMMIT` of IMMEDIATE txn | Loser sees `rowcount≠1` or IntegrityError → Forbidden |
| `execute_resolution` | Successful `UPDATE resolutions SET execution_status='executed' WHERE … AND execution_status='pending'` with `rowcount=1` then `COMMIT` | Loser Forbidden; effect applied only inside same txn before status flip |
| `cast_vote` | Insert/accept of vote row while proposal still open | App-level status check (open) + uniqueness |
| `revoke_member` then `execute` | Membership row inactive before executor auth check in execute txn | Executor re-checked inside IMMEDIATE |

## Cross-process evidence

- `tests/test_forge_probatio_multiprocess.py`: two OS processes, independent `ForumEngine` connections → exactly one close winner; exactly one execute effect (one board row).
- Thread-level concurrent close also covered in MAXIMA (`test_concurrent_close_threads_single_resolution`) — **not** used as sole proof of cross-process safety.

## What BEGIN IMMEDIATE protects

- Serializes writers acquiring the SQLite write lock.
- Combined with conditional UPDATE, enforces single closer / single executor among concurrent connections.

## What it does not protect

- External side effects outside the txn (Prisma seal, VHub task create, mail send).
- Network-partition multi-node consensus (single-node SQLite authority).
