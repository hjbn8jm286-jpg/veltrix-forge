# Property Test Report

## Generator

`tests/test_forge_probatio_property.py`

- Seeds: `0..19` (20 sequences)
- Steps per seed: 50
- Ops: join, propose, vote, close, execute, revoke, dup_execute, forbidden_propose

## Results

All seeds passed invariant probes:

- I1 forum_id ≠ domain_id
- G3 ≤1 resolution per proposal
- Executed resolutions must be `passed`

No counterexample files written under `evidence/probatio/property-cex/`.

## On failure policy

Automatic dump: `evidence/probatio/property-cex/seed-{N}.txt` with exception + implied op log from runner.

## Coverage note

Seeded random sequences increase state diversity beyond fixed unit tests; they do **not** replace model BFS or multiprocess races.
