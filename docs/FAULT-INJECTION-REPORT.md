# ADVERSARIA Fault Injection Report

Suite: `tests/test_forge_adversaria_fault.py` (isolated temp dirs only).

| Fault | Result |
|---|---|
| Crash after close commit | single durable resolution |
| Commit OperationalError proxy | abort; recover to single close |
| Illegal propose | forum retained (no DB wipe) |

No automatic DB reset to hide defects. No host/env destruction.
