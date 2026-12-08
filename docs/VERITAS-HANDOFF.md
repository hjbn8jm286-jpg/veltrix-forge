# VERITAS Handoff — FORGE PROBATIO Research Candidate

## Official freeze (unchanged — do not replace without approval)

| Field | Value |
|---|---|
| Branch / tag context | forge-nativitas |
| Commit | `5342b13` |
| Pin | `bff9f52` |
| Phase5B | STANDBY |
| Phase6 EVOLUTIO | not started |
| production_clearance | false |
| live_market | 0 |

## Research candidate (PROBATIO)

| Field | Value |
|---|---|
| Branch | `forge-maxima-probatio` |
| Research tip | `6efb564` |
| Parent / MAXIMA baseline | `15d2c3e` |
| Hub note | #304 |
| Purpose | Formal invariants, model check, concurrency, fault, property, A/B/C schemes |

## Acceptance request

Request **independent VERITAS review** of the PROBATIO research freeze tip on `forge-maxima-probatio`.

**Do not** promote this tip over `5342b13` until VERITAS approval.

## Deliverables checklist

- [x] PROBATIO-FORMAL-SPEC.md
- [x] GOVERNANCE-STATE-MACHINE.md
- [x] INVARIANT-IMPLEMENTATION-MATRIX.md
- [x] LINEARIZABILITY-REPORT.md
- [x] MODEL-CHECKING-REPORT.md
- [x] COUNTEREXAMPLE-LEDGER.md
- [x] CROSS-SERVICE-TRANSACTION-SPEC.md
- [x] FAULT-INJECTION-REPORT.md
- [x] PROPERTY-TEST-REPORT.md
- [x] ARCHITECTURE-BENCHMARK.md
- [x] SECURITY-HARDENING-DIFF.md
- [x] FULL-REGRESSION-REPORT.md
- [x] VERITAS-HANDOFF.md
- [x] Models under `probatio/models/`
- [x] Tests under `tests/test_forge_probatio_*.py`
- [x] Evidence + SHA256SUMS under `evidence/probatio/`

## Explicit non-claims

- Not a full-system mathematical proof.
- TLC not executed.
- Prisma LIVE_PARTIAL only; matrix PASS = false.
- No Native Phase5B/6 start.
- No Host product surface expansion beyond research verification.
