# Counterexample Ledger

## Search counterexamples (BFS)

None. `search_counterexamples=[]` in `evidence/probatio/model-check.json`.

## Attack scripts (expected denies)

These are deliberate illegal traces; model and Host must **deny**. Unexpected accept would be a ledger FAIL entry.

| Attack ID | Trace sketch | Model | Host mapping test |
|---|---|---|---|
| G6_propose | propose `grant_decrypt` | ActionError | maxima `test_G6_*` |
| G2_dup | double vote same principal | ActionError | maxima `test_G1_G2_*` |
| G5_dup_exec | execute twice | ActionError | maxima + mp execute |
| G4_tamper_exec | mutate body after close | ActionError | `test_model_counterexample_maps_to_forge` |
| G4_revoked_exec | revoke executor then execute | ActionError | fault `test_revoke_then_execute_denied` |

## Property-test counterexamples

Seeds `0..19` × 50 steps: no failures. Directory `evidence/probatio/property-cex/` reserved for automatic seed dumps on failure.

## Policy

Any future real counterexample must:

1. Be recorded here with seed / minimal op sequence.
2. Be converted to a Host unittest when feasible.
3. Be re-run after fix in model + Host + property suite.
