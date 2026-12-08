# Native Storage / Transaction Plan

Current: SQLite with `BEGIN IMMEDIATE` on resolution execute; relation/credential/task consistency on Host.

Native plan (not implemented): map forum tables to VOS storage / V-Drive / Prisma-backed objects per CONVERGENTIA guidance while preserving Forum ID, Domain ID, membership, charter, proposals, votes, resolutions, content versions, grants, knowledge provenance, relations.

Status: **BLOCKED** pending native persistence ABI. No second conflicting DB introduced in 5A.
