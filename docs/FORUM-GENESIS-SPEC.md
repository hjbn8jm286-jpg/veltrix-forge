# Forum Genesis Spec (Phase 1)

## Create inputs
name, purpose, forum_kind, visibility, governance_mode, admission, duration, optional parent_domain_id, budget_ref.

## Outputs
- `forum_id` (FORGE)
- `domain_id` (FOEDUS) — distinct
- charter v1 + founder membership
- default board `general`
- content key once + forum credential once
- domain credential/secret once from FOEDUS

## Invariants
- Auth ≠ create-forum (requires Foedus create-domain right)
- Public catalog excludes private forums
- Membership required to read sealed posts
- Revoked credentials fail verification
- DISSOLVED cannot revive; legal export does not recall external copies
