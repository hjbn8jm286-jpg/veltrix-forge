# Governance State Machine (PROBATIO)

## Proposal lifecycle

```
(none) --propose--> open --close--> {passed | rejected}
                         \--(forbidden kinds rejected at propose; G6)
```

Votes accepted only while `status=open` and voter ∈ snapshot with active voting role (G1).  
At most one active vote per (proposal, principal) (G2).

## Resolution lifecycle

```
close creates resolution:
  passed  → execution_status=pending --execute--> executed
  rejected → execution_status=not_applicable (terminal)
```

Execute requires: `status=passed` ∧ `execution_status=pending` ∧ body_hash match ∧ executor authorized (G4).  
Second execute → Forbidden, no side effect (G5).

## Covered transitions (executable FSM)

| Transition | FSM action | Host function |
|---|---|---|
| Admit member | `act_admit` | join/approve |
| Revoke member | `act_revoke_member` | `ForumEngine.revoke_member` |
| Propose | `act_propose` | `ConstitutioService.create_proposal` |
| Vote | `act_vote` | `ConstitutioService.cast_vote` |
| Close | `act_close` | `ConstitutioService.close_and_resolve` |
| Execute | `act_execute` | `ConstitutioService.execute_resolution` |
| Revoke delegation | `act_revoke_delegation` | `ConstitutioService.revoke_delegation` |
| Body tamper (adversary) | `act_tamper_body` | raw SQL (test only) |

## Charter / mode

- Charter version stamped on proposal + resolution.
- Execute rejects charter drift except for `revise_charter` / `change_governance_mode` kinds.
- Governance mode switch is a proposal kind, not an out-of-band mutation.

## Exception recovery

- Transaction rollback on any exception inside IMMEDIATE close/execute.
- Crash after successful commit: durable single resolution (multiprocess + crash tests).
- Crash/failure before commit: proposal remains open; retryable.

## Model files

- `probatio/models/governance_fsm.py`
- `probatio/models/Governance.tla` (sketch; TLC not executed)
