# Domain Integration

FOEDUS root: `~/Veltrix-Federation-Foedus/veltrix-federation` (path import only; not vendored).

| FORGE action | FOEDUS call |
|---|---|
| create forum | `create_root` / `create_child` |
| join | `request_join` / `approve_join` |
| revoke | `revoke_member` |
| seal | `set_lifecycle(ARCHIVED|DISSOLVED)` |
| parent decrypt | Foedus `try_read_secret` + FORGE `try_decrypt_as` both Forbidden |

No second federation stack. Cross-node Foedus: not claimed in Phase1.
