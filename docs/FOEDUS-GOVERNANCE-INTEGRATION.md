# FOEDUS Governance Integration

## Pin (readonly)

- Path: `~/Veltrix-Federation-Foedus/veltrix-federation`  
- Commit: `7f48609177492b72d3a5a94158dc64e9c0fd8683`  
- Package: `veltrix_foedus`  
- Source hashes: see `pins/SOURCES.json`  
- FORGE **does not** modify FOEDUS sources.

## Authority split

| Concern | Authority |
|---------|-----------|
| Domain create / child / lifecycle | FOEDUS |
| Domain membership credentials | FOEDUS |
| Forum charter / proposals / votes | FORGE |
| Forum sealed content keys | FORGE (local envelope; not Foedus decrypt) |

No second conflicting domain-governance authority. Forum proposals never call Foedus to grant decrypt.

## Interface version

DominiumEngine methods used: `principal`, `create_root`, `create_child`, `request_join`, `approve_join`, `revoke_member`, `set_lifecycle`.
