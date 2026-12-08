# FORGE Formal Invariants (MAXIMA)

Predicates below are intended for property tests / model checking. Host implementation must not silently weaken them.

## Identity & isolation

- **I1** `forum_id ≠ domain_id` for every ACTIVE forum.  
- **I2** Membership in forum F never implies decrypt right on forum G.  
- **I3** Parent/domain governance subject ∉ decrypt(F) unless F-member with content key.  
- **I4** Public discovery set ∩ private forum_ids = ∅.

## Governance state machine

States for proposal: `open → {passed, rejected}` (terminal for voting).  
Resolution: `pending → executed` or `not_applicable`.

- **G1** No vote accepted unless `status=open` ∧ principal ∈ snapshot ∧ active voting role on same forum.  
- **G2** At most one non-withdrawn vote per (proposal, principal).  
- **G3** `close` is atomic: exactly one resolution row per proposal_id.  
- **G4** `execute` succeeds only if `status=passed` ∧ `execution_status=pending` ∧ body_hash matches ∧ executor authorized.  
- **G5** Second execute is a no-side-effect rejection (idempotent deny).  
- **G6** Forbidden kinds `{grant_decrypt, revive_revoked, disable_crypto_boundary}` never enter `open`.

## Quorum / tally

- **T1** `quorum_needed = ceil(eligible * quorum)`.  
- **T2** Abstain counts in `cast` for quorum, excluded from pass_ratio denominator.  
- **T3** `passed ⇔ quorum_met ∧ ratio_ok` for `member_majority`.

## Delegation & entities

- **D1** Delegation scopes ⊆ allowed set; never includes private decrypt.  
- **D2** Revoked or expired delegation ⇒ scope checks false.  
- **E1** `bot|agent|application` ⊭ voting roles.  
- **E2** Revoked entity_member ⇒ no research task / report publish.

## Resources

- **R1** `runs_used ≤ run_limit` (local counter; not VTX ledger).  
- **R2** `live_market = 0`; no shadow balance minting.

## Persistence

- **P1** Single authority store for FORGE business tables (no dual-write).  
- **P2** Crash between execute effect and status flip must not leave `executed` without effect, nor effect without `executed` (IMMEDIATE txn).
