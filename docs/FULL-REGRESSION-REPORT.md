# FULL-REGRESSION-REPORT — PROBATIO

**Branch:** `forge-maxima-probatio`  
**Log:** `evidence/probatio/full-regression.log`  
**Result:** OK — 39 unittest methods in combined PROBATIO regression run.

## Separate counters (no mixing)

### A. Historical chapter gates (84 gates / 4 methods)

| Method | Gates |
|---|---:|
| `test_chapter30_two_forums_fifteen_gates` | 15 |
| `test_chapter23_twenty_two_gates` | 22 |
| `test_chapter22_twenty_five_gates` | 25 |
| `test_chapter27_twenty_two_gates` | 22 |
| **Total gates** | **84** |
| **Unittest methods** | **4** |

### B. NATIVITAS 5A readiness

| Method | Count |
|---|---:|
| `test_phase5a_readiness_gates` | 1 method (5A readiness; Phase5B=STANDBY asserted) |

### C. MAXIMA adversarial (12 independent cases)

| Suite | Unittest methods |
|---|---:|
| `tests.test_forge_maxima_adversarial` | **12** |

### D. PROBATIO formal / implementation

| Suite | Unittest methods |
|---|---:|
| model | 4 |
| property | 1 |
| multiprocess | 2 |
| schemes | 3 |
| fault | 6 |
| prisma adversarial | 6 |
| **PROBATIO subtotal** | **22** |

### E. Model checking (not unittest methods)

| Metric | Value |
|---|---|
| states_explored | 3005 |
| result | PASS |

### Combined run arithmetic check

4 (chapter) + 1 (5A) + 12 (MAXIMA) + 22 (PROBATIO) = **39** unittest methods — matches log.

## Policy flags

- `production_clearance=false`
- `live_market=0`
- Phase5B STANDBY
- Phase6 EVOLUTIO not started
- Official freeze `5342b13` / `bff9f52` not replaced
