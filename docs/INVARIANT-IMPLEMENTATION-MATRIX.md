# Invariant → Implementation Matrix

Source: `docs/FORMAL-INVARIANTS.md`. Class: S=safety, L=liveness, E=external assumption.

| ID | Class | Business object | Function / check | DB / txn | Tests |
|---|---|---|---|---|---|
| I1 | S | forum vs domain | `create_forum` assigns distinct ids | `forums.forum_id` / `domain_id` | maxima I1; property probe |
| I2 | S | membership ≠ decrypt | vault keys per-forum; no cross grant | content key material | vault + prisma no-auto-disclose |
| I3 | S | parent domain | domain subject ∉ decrypt unless F-member | vault | LIVE_PARTIAL prisma gov test |
| I4 | S | discovery | `foed.discover` excludes private | visibility filter | maxima I4 |
| G1 | S | vote | `cast_vote` requires open + snapshot + role | votes table | maxima G1_G2 |
| G2 | S | vote uniqueness | reject duplicate principal vote | UNIQUE / app check | model + maxima |
| G3 | S | close | `close_and_resolve` IMMEDIATE + conditional UPDATE | `resolutions.proposal_id` uniqueness | mp + maxima concurrent |
| G4 | S | execute | auth + hash + pending | conditional UPDATE pending→executed | model map + maxima |
| G5 | S | idempotent deny | second execute Forbidden | rowcount≠1 | maxima G4_G5; mp execute |
| G6 | S | forbidden kinds | reject at propose | never insert open | maxima G6; property |
| T1 | S | quorum | `ceil(eligible*quorum)` | charter fields | maxima T1 |
| T2 | S | abstain | in cast, out of pass ratio denom | tally dict | constitutio e2e |
| T3 | S | majority | passed ⇔ quorum∧ratio | tally | constitutio e2e |
| D1 | S | delegation scopes | scopes ⊆ allowed; no private decrypt | `delegations` | FSM D1 |
| D2 | S | revoke/expire | inactive ⇒ checks false | status=revoked | FSM revoke |
| E1 | S | digital entities | bot/agent/app ⊭ voting roles | admit check | maxima entity |
| E2 | S | revoked entity | no task/report | entity_member status | intelligentia e2e |
| R1 | S | runs | `runs_used ≤ run_limit` | local counter | FSM R1 |
| R2 | S | market | `live_market=0` | constant | FSM R2; policy |
| P1 | S | single store | FORGE business tables in one SQLite | no dual-write | architecture |
| P2 | S | crash consistency | effect+status same IMMEDIATE txn | BEGIN IMMEDIATE | fault + maxima apply fail |

## External-service assumptions (E)

- Prisma grant/revoke/read correctness relies on freeze `57c5aa9` bridge behavior (LIVE_PARTIAL).
- VHub/V-Mail notifications are best-effort side channels; not covered by SQLite rollback.
- Native Phase5B/6 out of scope (STANDBY).
