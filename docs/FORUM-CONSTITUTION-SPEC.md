# Forum Constitution Spec

Versioned charter body (`forum_charters` table) with integrity signature fingerprint.

## Required sections

1. purpose  
2. governance_mode (`founder|joint|delegated|hybrid|council|custom`)  
3. membership / admission  
4. rights_duties  
5. decision_procedure  
6. voting_rules (quorum, pass_ratio, eligibility, duplicate/cross-forum policy)  
7. admin_powers  
8. disclosure  
9. appeals  
10. amendment  
11. succession  
12. exit_dissolve  
13. crypto_invariants (non-negotiable)

## Persistence

- Each revision inserts a new `(forum_id, version)` row.
- `forums.charter_version` points at current.
- Auth source recorded in audit (`charter.published` or resolution evidence).
- Schema: `forge-constitutio/0.2`.

## Bounds

Charter may not authorize decrypt of private content, revive revoked credentials, or disable crypto boundaries.
