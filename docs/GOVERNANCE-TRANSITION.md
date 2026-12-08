# Governance Transition

Legal transitions (examples): founder→joint, joint→delegated, delegated→hybrid, succession, role replacement.

## Rules

1. Transition uses proposal kind `change_governance_mode`.  
2. Always decided by `member_majority` (even when leaving founder mode).  
3. Approval must follow **pre-transition** still-valid rules.  
4. Execution updates `forums.governance_mode` and stamps a new charter version.  
5. Direct SQL / field edits are out of band and not an authorized path.

In-flight proposals after charter change: non-revise kinds require matching charter_version at execute or fail with reconfirm.
