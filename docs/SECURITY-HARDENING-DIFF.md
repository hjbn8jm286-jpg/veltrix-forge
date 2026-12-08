# Security Hardening Diff (PROBATIO research)

## Relative to official freeze

| Ref | Role |
|---|---|
| `5342b13` / `bff9f52` | Official NATIVITAS freeze — **not replaced** |
| `15d2c3e` | MAXIMA research baseline (parent of this work) |
| `forge-maxima-probatio` tip | PROBATIO research candidate (this commit) |

## Hardening / verification added on research branch

1. Executable governance FSM + BFS model checker with attack scripts.
2. Multiprocess close/execute linearizability tests (beyond in-process locks).
3. Fault injection: crash-after-commit, lock contention, corruption, disk-full proxy, outbox replay.
4. Seeded property sequences (20×50) with cex dump hooks.
5. Three-scheme isolation experiments A/B/C + bench numbers.
6. Cross-service outbox + idempotent op_id sketch.
7. Prisma 57c5aa9 adversarial suite retaining LIVE_PARTIAL / matrix=false.
8. Model↔Host mapping test for G4 body tamper.

## Product code changes vs 15d2c3e

PROBATIO primarily adds `probatio/` research package, tests, and docs. Host `constitutio` IMMEDIATE+conditional UPDATE hardening was introduced in MAXIMA (`15d2c3e`) and remains the enforcement backbone.

## Known limits

- TLC not run.
- Prisma full permission matrix not claimed.
- Cross-service atomicity not claimed.
- Phase5B / Phase6 not started.
