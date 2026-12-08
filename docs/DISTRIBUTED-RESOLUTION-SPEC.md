# Distributed Resolution Spec

Store: `adversaria/distributed_resolution.py`

Fields: `decision_id`, `op_id` (UNIQUE), `auth_ref`, `status`, `effect_json`, outbox.

Rules:

- Stale/hist auth_ref rejected at begin
- Execute uses IMMEDIATE + conditional pending→executed
- Duplicate op_id rejected
- Outbox enqueue idempotent by op_id
- Reconcile reports pending decisions/outbox — **local SQLite ≠ global txn**
