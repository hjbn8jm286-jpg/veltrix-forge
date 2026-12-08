# FULL-REGRESSION-REPORT — Phase 3

```bash
cd ~/Veltrix-Forge
python3 -B -m unittest tests.test_forge_foederatio_e2e tests.test_forge_constitutio_e2e tests.test_forge_genesis_e2e -v
```

| Suite | Result |
|-------|--------|
| FOEDERATIO Ch22 | 25/25 PASS (local dual-host; no WAN claim) |
| CONSTITUTIO Ch23 | 22/22 PASS (re-run) |
| GENESIS Ch30 | 15/15 PASS (re-run) |

Baseline: constitutio `@0a37af9` / pin `008df94`. FOEDUS `7f48609` readonly.
