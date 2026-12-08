# Concurrent Governance Report

Multiprocess tests: `tests/test_forge_adversaria_concurrent.py`

- Dual-process close → exactly one resolution
- Dual-process execute → exactly one effect

Linearization points remain conditional UPDATE under BEGIN IMMEDIATE (PROBATIO/LINEARIZABILITY).
