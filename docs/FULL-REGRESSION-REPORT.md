# FULL-REGRESSION-REPORT — Phase 2 CONSTITUTIO

## Genesis Chapter 30 (must remain 15/15)

```bash
cd ~/Veltrix-Forge
python3 -B -m unittest tests.test_forge_genesis_e2e -v
```

Result: **PASS** (re-run on `forge-constitutio`; not recycled `5843e3b` evidence alone).

## Constitutio Chapter 23 (22/22)

```bash
python3 -B -m unittest tests.test_forge_constitutio_e2e -v
```

Result: **PASS**.

## Combined

```bash
python3 -B -m unittest tests.test_forge_constitutio_e2e tests.test_forge_genesis_e2e -v
```

Log: `evidence/phase2-constitutio-e2e.log` — Ran 2 tests … OK.

## Baseline

- Genesis freeze: `5843e3b25aa7b9402d90c461b47fa919a33cdbbd`  
- FOEDUS: `7f48609` readonly  
- Hub decision: `ff4dca49269a85e8`  
- Prior handoff: `#258`
