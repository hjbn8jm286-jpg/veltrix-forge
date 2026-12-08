# FORGE Architecture — Phase 0/1

**Product:** Veltrix OS autonomous forum genesis  
**Not:** V-Lens PluginForge (`~/Documents/ChatGPT/ScreenLens/Forge`)  
**Workspace:** `~/Veltrix-Forge` · branch `forge-genesis`  
**Status:** Phase 0 FUNDAMENTUM + Phase 1 GENESIS host candidate  
`production_clearance=false` · `live_market=0`

## Layering

```
FORGE ForumEngine (forum business: boards/topics/posts/charter/members)
    ↓ Forum ID ≠ Domain ID
FOEDUS DominiumEngine (visibility, membership, lifecycle, catalog)
    ↓ reuses
Genesis + Sovereign (domains, charters)
Identity pattern (Principal) / Vault pattern (per-forum key namespace)
```

## Hard distinctions

| Concern | Owner |
|---|---|
| Forum identity / content / community UX | FORGE |
| Domain security / trust / catalog privacy | FOEDUS |
| Agent software engineering / PluginForge | V-Lens Forge 0.0.4 (separate) |
| Authoritative tasks | VHub (not built here) |
| Ledger | VTX (`live_market=0` refs only) |

## Phase map

| Phase | Code status |
|---|---|
| 0 FUNDAMENTUM | Done — docs + Foedus path pin |
| 1 GENESIS | Done — host E2E 15/15 |
| 2 CONSTITUTIO | Deferred (joint voting / appeals) |
| 3–6 | Deferred |

## Honest limits (Phase 1)

- Host Python + SQLite; **not** VOS native client.
- Cross-node Foedus / live Bridge / public internet: **BLOCKED / not claimed**.
- Seal algorithm `forge-seal/v0-hmac-xor` is stdlib prototype, not production AEAD.
- Content key envelopes are local file permissions, not HSM (`hardware_hsm=false`).
