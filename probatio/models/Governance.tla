---- MODULE Governance ----
\* FORGE PROBATIO TLA+ sketch — executable checking via Python BFS (TLC not installed here).
\* Assumptions: single forum; no wall-clock deadlines; external Prisma/VHub out of scope.

EXTENDS Naturals, FiniteSets, Sequences

CONSTANTS Principals, ForbiddenKinds

VARIABLES charterVer, members, proposals, resolutions

TypeOK ==
  /\ charterVer \in Nat
  /\ members \subseteq [principal: Principals, role: STRING, active: BOOLEAN]

\* Safety sketches (informal TLC predicates)
G3_OneResolutionPerProposal ==
  \A p \in DOMAIN proposals:
    Cardinality({r \in DOMAIN resolutions: resolutions[r].proposalId = p}) <= 1

G5_NoDoubleExecute ==
  \A r \in DOMAIN resolutions:
    resolutions[r].execStatus \in {"pending", "executed", "not_applicable"}

G6_NoForbiddenOpen ==
  \A p \in DOMAIN proposals:
    proposals[p].status = "open" => proposals[p].kind \notin ForbiddenKinds

====
