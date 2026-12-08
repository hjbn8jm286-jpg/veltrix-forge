# FULL-REGRESSION-REPORT — Phase 5A

## 84-gate statistics (clarified)

Unittest methods: **4** historical + **1** 5A readiness = **5** methods in combined run.

Gate assertions (chapter gates inside methods):

| Suite | Gates | Method |
|-------|------:|--------|
| GENESIS Ch30 | 15 | `test_chapter30_two_forums_fifteen_gates` |
| CONSTITUTIO Ch23 | 22 | `test_chapter23_twenty_two_gates` |
| FOEDERATIO Ch22 | 25 | `test_chapter22_twenty_five_gates` |
| INTELLIGENTIA Ch27 | 22 | `test_chapter27_twenty_two_gates` |
| **Historical total** | **84** | **4 methods** |
| NATIVITAS 5A | readiness assertions | `test_phase5a_readiness_gates` |

**84 ≠ 84 unittest.TestCase entries.** It is 15+22+25+22 chapter gates.

## Commands

```bash
cd ~/Veltrix-Forge
python3 -B -m unittest tests.test_forge_nativitas_5a tests.test_forge_intelligentia_e2e tests.test_forge_foederatio_e2e tests.test_forge_constitutio_e2e tests.test_forge_genesis_e2e -v
```

Result on this candidate: **5 methods OK**; historical **84/84 gates** re-run; 5A readiness PASS; Native LIVE **not** claimed.
