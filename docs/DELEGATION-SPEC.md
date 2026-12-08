# Delegation Spec

Authorized governors may delegate **named scopes** to members.

## Required fields

grantor, grantee, scope[], expires_at, revoke path, status.

## Allowed scopes (Phase 2)

`moderate_content`, `approve_members`, `manage_boards`, `propose_governance`

## Forbidden

`read_private_content`, `export_content_key`, any decrypt / crypto-boundary scope.

## Lifecycle

- Create → `status=active`, optional role stamp `delegated_governor`.  
- Revoke → `status=revoked`; scope checks fail immediately.  
- Expiry → treated inactive when `expires_at < now`.
