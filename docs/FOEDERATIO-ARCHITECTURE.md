# FOEDERATIO Architecture (FORGE Phase 3)

Product: **FORGE** (≠ PluginForge). Branch: `forge-foederatio`.

## Authority split

| Concern | Owner |
|---------|-------|
| Domain / trust / Treaty / peer discovery | FOEDUS (readonly pin `7f48609`) |
| Forum business relations, citations, joint topics | FORGE FoederatioService |
| Forum charter / votes | FORGE ConstitutioService |

## Transport honesty

- **LIVE:** Dominium + TreatyEngine over **localhost dual-host HTTP** (two ForumEngine nodes).
- **STUB:** `veltrix_treaty/routing.py` (docstring only) — messaging uses Treaty routes/outbox.
- **INTERFACE_ONLY:** Bridge SBA, V-Mail, V-Lens, Prisma.
- **BLOCKED:** cross-node QEMU/WAN federation claim; Engineering Center `:8775`.

Forum relation ≠ security credential. Treaty is Foedus authority.
