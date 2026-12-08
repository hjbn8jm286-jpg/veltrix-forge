# Multi-Forum Formal Model

Executable world: `adversaria/models/multi_forum_fsm.py`  
Checker: `adversaria/models/model_checker.py` (`adversaria-multi-forum-bfs` 0.1.0)

## State

Forums (id, domain, mode, charter, members, visibility, secrets), Relations, Decisions, partition set, observations.

## Abstractions / reductions

- Fixed three forums (A/B/C labels) — symmetry via stable ids, not unbounded replication
- Bounded depth/states in BFS
- Network anomalies in separate `network_model` (not full product with world BFS)

## Inherits PROBATIO

I1, I4, G2–G6, E1, D1, R1/R2, P2 plus federation XF_* and IF_* predicates.
