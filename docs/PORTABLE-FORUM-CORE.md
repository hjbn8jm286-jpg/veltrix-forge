# Portable Forum Core

Existing modules mapped without rewrite:

| Layer | Module |
|-------|--------|
| Domain core | `ForumEngine` |
| Governance | `ConstitutioService` |
| Federation | `FoederatioService` |
| Entities/cognitio | `IntelligentiaService` |
| Persistence | `ForumStore` SQLite |
| Host adapter | process API |
| Native adapter | BLOCKED |
| UI | BLOCKED |

Host continues to run full regressions. Native adapter must not fork a second database authority.
