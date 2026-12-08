# Delegation Graph Security

Module: `adversaria/models/delegation_graph.py`

## Attacks covered

- Forbidden scopes (`read_private_content`, `export_content_key`)
- Self-delegation
- Cycles (bounded DFS)
- Expiry
- Revoke
- Double-count prevention via set-union of scopes

## Host alignment

`ConstitutioService.delegate` / `revoke_delegation` / `_has_scope` — expires_at checked; decrypt scopes Forbidden.
