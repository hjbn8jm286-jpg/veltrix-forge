# Network Partition Report

Model: `adversaria/models/network_model.py` + world `partition` set.

| Scenario | Behavior |
|---|---|
| Propose/activate relation while partitioned | fail-closed |
| Execute with `remote:` auth while partitioned | fail-closed |
| Local vote/propose/close | allowed (local class) |
| Dup / drop / delay / reorder | exercised in unit tests |

**Not claimed:** simultaneous strong consistency + availability under partition.  
**Not equal to:** real WAN or QEMU federation soak.
