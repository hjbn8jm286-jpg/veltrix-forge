# Prisma Authorization Report

Freeze: `57c5aa979d755a3119dc63cbc8a5bdafae018a78` (unchanged; FORGE does not modify Prisma sources).

Bridge: Veritas `prisma-sovereign-57c5aa9` prisma-bridge via Evolutio `PrismaClient`.

Exercised on 5A:

- create + import (public partition)
- grant subject read → authorized read OK
- revoke → subsequent read DENIED
- outsider private partition DENIED
- verify + cold re-verify

`full_prisma_permission_matrix_pass=false`.
seal/verify alone ≠ complete permission system PASS.
