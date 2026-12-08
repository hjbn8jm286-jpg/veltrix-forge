# Voting Protocol

## Proposal fields

`proposal_id`, forum, kind, immutable `body` + `body_hash`, charter_version, proposer, decision_rule, quorum, pass_ratio, deadline, voter_snapshot, status.

Silent body replacement during voting is rejected via `body_hash`.

## Choices

`aye` | `nay` | `abstain`. Withdraw + revote allowed when charter permits (implementation: withdraw then new choice).

## Eligibility

1. Snapshot at proposal creation (`voter_snapshot`).  
2. Must still be active voting-role member of **that** forum at cast time.  
3. Execution separately re-checks executor authority and charter version.

Historical snapshot never restores revoked current permissions.

## Quorum / pass

- Quorum: cast (incl. abstain) ≥ ceil(eligible × quorum).  
- Pass ratio: aye / (aye+nay) ≥ pass_ratio when decisive votes > 0.  
- Unanimity / role-veto: extensible via decision_rule; Phase 2 ships `member_majority` and `founder_decide`.

## Anti-abuse

Duplicate vote forbidden; cross-forum vote forbidden; no validity without qualification checks.
