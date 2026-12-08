# CONSTITUTIO Architecture (FORGE Phase 2)

Product: **FORGE** (autonomous forum). Not V-Lens PluginForge.

## Layers

| Layer | Owner | Role |
|-------|-------|------|
| Domain / federation authority | FOEDUS DominiumEngine (read-only pin) | Domain lifecycle, domain membership, domain credentials |
| Forum business + charter | FORGE ForumEngine | Forums, boards, sealed content, membership |
| Forum governance | FORGE ConstitutioService | Constitution, proposals, votes, resolutions, delegation |
| Evidence / crypto containers | Prisma (INTERFACE_ONLY where unavailable) | Future sealed governance evidence |
| Notifications | V-Mail / V-Pulse outbox | Formal + realtime event stubs |
| Meetings | V-Lens UNIVERSAL CONGRESS | Reserved; no meeting core in Phase 2 |

## Invariants

- Forum ID ≠ Domain ID.
- Forum governance scope ≠ domain governance scope.
- Charter cannot exceed domain authorization or crypto safety.
- Parent domain ≠ decrypt private forum content.
- Governance power ≠ information read right.
- Votes cannot mutate cryptographic boundaries (`grant_decrypt` forbidden).

## Runtime

Host Python + SQLite under `~/Veltrix-Forge`. **Not Native.**  
Genesis freeze: `5843e3b`. Branch: `forge-constitutio`.  
FOEDUS pin: `7f48609` (readonly).
