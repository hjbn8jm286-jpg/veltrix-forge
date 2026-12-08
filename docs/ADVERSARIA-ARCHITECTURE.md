# ADVERSARIA Architecture

**Branch:** `forge-maxima-adversaria` @ `78ca3f1`  
**Accepts PROBATIO freeze:** `6efb564` (docs pin `cdb6e15`) — **read-only / unmodified**  
**Official NATIVITAS freeze:** `5342b13` / `bff9f52` (unchanged)  
**Hub:** memory `dad29209a691bc24`, handoff `#318`  
**Phase5B:** STANDBY · **Phase6:** not started · `production_clearance=false` · `live_market=0`

## Mission

Multi-forum, multi-subject adversarial governance: consistency, cross-forum auth, delegation conflicts, distributed decisions, revocation races, information flow, malicious isolation, partition recovery, cross-service reconciliation.

## Isolation forums

| Forum | Mode | Visibility |
|---|---|---|
| A | founder | public |
| B | joint | public |
| C | hybrid / delegated | private |

Cooperation is explicit; never auto-shares membership, vote, or decrypt.

## Package layout

- `adversaria/models/` — multi-forum FSM, delegation graph, treaty FSM, network model, BFS checker
- `adversaria/distributed_resolution.py` — Decision/Op ID store + outbox
- `adversaria/info_flow.py` — twin-world public-view probe
- `adversaria/schemes/competition.py` — A/B/C under replay pressure
- `tests/test_forge_adversaria_*.py`

## Non-claims

- Not unconditional CAP under partition
- Not WAN/QEMU federation acceptance
- Not absolute non-interference
- Prisma remains LIVE_PARTIAL / `matrix_pass=false`
- Does not replace `5342b13` or modify `6efb564`
