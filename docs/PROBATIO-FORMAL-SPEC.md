# PROBATIO Formal Specification

**Branch:** `forge-maxima-probatio` @ `6efb564`  
**Research baseline:** `15d2c3e`  
**Official NATIVITAS freeze (unchanged):** `5342b13` / pin `bff9f52`  
**Hub note:** #304  
**production_clearance:** false · **live_market:** 0 · **Phase5B:** STANDBY · **Phase6 EVOLUTIO:** not started

## Goal

Elevate FORGE governance verification from ordinary functional tests to formal invariants, state-space exploration, concurrency/transaction correctness, and real fault-recovery checks — under explicit assumptions and scope.

## Claims in scope

Within the model + Host SQLite implementation + Prisma LIVE_PARTIAL bridge exercises:

1. Legal governance can complete.
2. Illegal governance cannot take effect.
3. The same resolution cannot execute twice with side effects.
4. Revoked authority cannot be revived from historical state alone.
5. Concurrent close/execute cannot break governance consistency (single resolution / single execute).
6. Private information is not auto-disclosed by governance privilege expansion (Prisma LIVE_PARTIAL).

## Non-claims

- Not a mathematical proof of the entire production system.
- TLC was not run (TLA+ sketch only); executable check is Python BFS.
- SQLite local transactions ≠ cross-service atomicity (Prisma / VHub / V-Mail).
- `full_prisma_permission_matrix_pass=false` retained.
- Does not replace official freeze `5342b13`.

## Artifacts

| Artifact | Path |
|---|---|
| Invariants source | `docs/FORMAL-INVARIANTS.md` |
| Executable FSM | `probatio/models/governance_fsm.py` |
| Model checker | `probatio/models/model_checker.py` |
| TLA+ sketch | `probatio/models/Governance.tla` |
| Outbox sketch | `probatio/outbox.py` |
| Schemes A/B/C | `probatio/schemes/` |

## Tooling

| Tool | Version / note |
|---|---|
| Python BFS model checker | `probatio-python-bfs` 0.1.0 |
| TLA+/TLC | sketch only; TLC not installed in this environment |
| hypothesis | not required; custom seeded property tests |

## Assumptions (model)

- Single-forum abstract state for BFS.
- `founder_decide` close uses explicit approve flag.
- No wall-clock voting deadlines.
- External Prisma/VHub/Native effects out of model scope (see CROSS-SERVICE-TRANSACTION-SPEC).
