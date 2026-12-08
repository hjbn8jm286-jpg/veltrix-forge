# Architecture Benchmark (A / B / C)

Identical workload: propose → close → execute × N, plus conflict close/execute denies.

Measured run (N=30): `evidence/probatio/architecture-bench.json`

| Scheme | elapsed_s | ops/s | writes | size_bytes | conflict_denies | notes |
|---|---:|---:|---:|---:|---:|---|
| A_sqlite_ipc_facade | 0.001876 | 47968.02 | 90 | 20480 | 2 | Current Host-like authority store |
| B_event_sourced | 0.051189 | 1758.19 | 90 | 40960 | 2 | rebuild_ok=true; tamper breaks chain |
| C_prisma_index | 0.640364 | 140.55 | 150 | 57030 | 2 | prisma_live=true (57c5aa9 seal) |

## Qualitative comparison

| Dimension | A | B | C |
|---|---|---|---|
| Transaction consistency | Strong local IMMEDIATE | Log append + projection rebuild | Index IMMEDIATE; Prisma seal external |
| Concurrency | SQLite writer lock | Append + conflict on projection update | Same as A for index; Prisma serializes seal |
| Audit integrity | audit table | Hash-chained events (stronger) | prisma_ref + index |
| Historical recovery | DB backup | Rebuild from log | Index + container recover/verify |
| Permission revoke | membership rows | revoke events | Prisma revoke LIVE_PARTIAL |
| Storage growth | moderate | higher (log) | containers dominate |
| Write amplification | low | medium | high when sealing |
| Query complexity | SQL direct | rebuild or snapshot query | join index + bridge |
| Native port cost | low (current) | medium | high (bridge+ABI) |
| Cross-node | weak alone | events shipable | Prisma objects shipable |
| Fault recovery cost | restore DB | replay log | restore index + containers |

## Verdict

No winner declared. A remains the practical Host authority under standby. B strengthens audit/rebuild. C adds confidentiality seals at propose cost; does not replace governance authority store (P1).
