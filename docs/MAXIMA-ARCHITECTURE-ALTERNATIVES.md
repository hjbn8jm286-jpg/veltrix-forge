# MAXIMA — Architecture Alternatives (Standby Research)

Scope: portable persistence + native adapter under NATIVITAS STANDBY.  
Constraint: no Host feature sprawl; no second authority database; no fake Native PASS.

## Problem

How should FORGE preserve Forum/Domain/governance/content/knowledge authority when moving from Host SQLite to VOS-native persistence without silent Host fallback or dual-write corruption?

## Scheme A — Single SQLite Core + Thin Native IPC Facade

**Idea:** Keep current transactional SQLite as the sole authority; EL0 service is a pure IPC façade over the same schema (or file moved into guest disk).

| Dimension | Assessment |
|-----------|------------|
| Architecture | Minimal rewrite; `portable.py` layers map 1:1 |
| Security | One authority; risk is guest disk exposure / IPC auth surface |
| Performance | Fine for forum scale; IPC hops dominate |
| Extensibility | Weak for multi-node forum shards |
| Maintenance | Lowest short-term cost; SQLite remains long-term dependency |

**Best when:** CONVERGENTIA delivers IPC quickly; single-node native first.

## Scheme B — Event-Sourced Governance Log + Materialized Views

**Idea:** Append-only governance events (propose/vote/close/execute/revoke) as the authority; SQLite/Prisma projections are rebuildable.

| Dimension | Assessment |
|-----------|------------|
| Architecture | Strong audit/replay; clearer formal state machine |
| Security | Tamper-evident hash chain possible; projection bugs become availability issues |
| Performance | Write-heavy; reads need snapshots |
| Extensibility | Excellent for federation evidence export |
| Maintenance | Higher complexity; migration from current tables required |

**Best when:** VERITAS/evidence continuity and cross-node treaty proofs dominate.

## Scheme C — Prisma-Backed Sovereign Objects + Local Index

**Idea:** Charter, resolutions, knowledge sealed in Prisma containers; SQLite holds only indexes/capabilities references.

| Dimension | Assessment |
|-----------|------------|
| Architecture | Aligns with information sovereignty; Forum ID≠Domain ID preserved in metadata |
| Security | Strong for confidential partitions; grant/revoke already LIVE_PARTIAL |
| Performance | Seal/verify cost per mutation; not ideal for every vote cast |
| Extensibility | Natural attachment to Evolutio evidence refs |
| Maintenance | Depends on Prisma native ABI; Host bridge is interim only |

**Best when:** confidential research forums and Prisma native service are first-class.

## Comparative verdict (standby)

| Priority | Preferred scheme | Rationale |
|----------|------------------|-----------|
| 5B first native bring-up | **A** | Fastest honest Native without dual authority |
| Long-term governance integrity | **B** (hybrid with A indexes) | Formal replay + adversarial recovery |
| Confidential cognitio | **C** for knowledge/charter artifacts; votes stay in A/B | Matches Prisma strength without sealing every ballot |

**Rejected:** dual-write Host SQLite + Native DB as co-authorities (violates standby + consistency red line).

## Next evidence gates (when CONVERGENTIA delivers)

1. Scheme A: EL0 IPC round-trip on fixed VOS candidate with same 84 chapter gates.  
2. Scheme B prototype: property tests that rebuild resolution state from event log equals live table.  
3. Scheme C: seal charter+resolution evidence; unauthorized partition still DENY after guest cold boot.
