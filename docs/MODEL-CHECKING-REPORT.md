# Model Checking Report

## Tool

| Field | Value |
|---|---|
| Checker | `probatio-python-bfs` |
| Version | 0.1.0 |
| Source | `probatio/models/model_checker.py` |
| TLA+ | `probatio/models/Governance.tla` (sketch only; **TLC not executed**) |

## Run (evidence/probatio/model-check.json)

| Metric | Value |
|---|---|
| states_explored | 3005 (unittest cap) / 5002 (standalone default) |
| transitions_attempted | 7055 (unittest run) |
| max_depth | 10 |
| max_states | 3000 (unittest) |
| invariant_failures_during_search | 0 |
| search_counterexamples | [] |
| attack_unexpected_accepts | [] |
| result | PASS |

## Invariants checked in model

I1, I4, G2, G3, G4, G6, E1, D1, R1, R2, P2

## Assumptions

- Single forum abstract model
- founder_decide uses founder_approve flag
- No wall-clock deadlines
- Prisma/VHub/Native external effects out of scope

## Interpretation

BFS PASS means: within the explored finite fragment and attack scripts, no invariant violation and no unexpected accept of known illegal actions. It is **not** a proof that the full Host+Prisma+Native system is correct.
