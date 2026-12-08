# Forum Discovery Spec

Reuses Dominium `public_catalog` + FORGE public forum rows.

- Public ACTIVE forums may appear with name, purpose, service_addr, research focus.
- Private forums **never** enter public directory.
- Restricted: only authorized fields (Phase3: treated as non-public for directory).
- Search/errors must not leak private existence or member topology (`assert_private_absent`).
