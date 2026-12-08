# FULL-REGRESSION-REPORT — ADVERSARIA

**Branch:** `forge-maxima-adversaria`  
**PROBATIO freeze (unmodified):** `6efb564` / pin `cdb6e15`  
**Official NATIVITAS freeze:** `5342b13` / `bff9f52`  
**Log:** `evidence/adversaria/full-regression.log`

## Separate counters (no mixing, no inherited PASS)

### Historical chapter gates

| | Count |
|---|---:|
| Gates | **84** |
| Unittest methods | **4** |

### NATIVITAS 5A

| | Count |
|---|---:|
| Readiness methods | **1** |

### MAXIMA adversarial

| | Count |
|---|---:|
| Methods | **12** |

### PROBATIO

| | Count |
|---|---:|
| Methods | **22** |

### Combined prior joint methods

| | Count |
|---|---:|
| Methods | **39** (= 4+1+12+22) |

### ADVERSARIA (new, independent)

| Suite | Methods |
|---|---:|
| model | 8 |
| network | 6 |
| property | 1 |
| multiforum | 7 |
| malicious | 7 |
| concurrent | 2 |
| fault | 3 |
| differential | 5 |
| **ADVERSARIA subtotal** | **39** |

### Model checking (not unittest methods)

| | Value |
|---|---|
| PROBATIO BFS states (reference freeze) | 3005 PASS |
| ADVERSARIA multi-forum BFS | see `evidence/adversaria/model-check.json` |

### Policy

Phase5B STANDBY · Phase6 not started · `production_clearance=false` · `live_market=0`

### Combined this run

39 prior joint + 39 ADVERSARIA = **78** unittest methods — matches `evidence/adversaria/full-regression.log`.

ADVERSARIA model states explored: **2500** PASS.
