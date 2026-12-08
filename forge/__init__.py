"""VELTRIX FORGE — autonomous forum genesis (NOT V-Lens PluginForge).

Phase 0/1 host candidate. Reuses FOEDUS Dominium; does not rebuild federation.
"""

__version__ = "0.2.0-forge-constitutio"
__product__ = "FORGE"
__not_pluginforge__ = True
__phase__ = "PHASE2-CONSTITUTIO"
__genesis_freeze__ = "5843e3b25aa7b9402d90c461b47fa919a33cdbbd"

FORUM_VISIBILITY = ("public", "restricted", "private")
FORUM_KINDS = (
    "community",
    "temporary",
    "task",
    "research",
    "professional",
    "private_relation",
)
FORUM_DURATION = ("standing", "temporary_24h", "temporary_7d", "temporary_30d", "task")
GOVERNANCE = ("founder", "joint", "delegated", "hybrid", "council", "custom")
ADMISSION = ("open", "approval", "invite", "credential", "fixed")
MEMBER_ROLES = (
    "founder",
    "governor",
    "admin",
    "moderator",
    "member",
    "observer",
    "auditor",
    "delegated_governor",
    "agent",
)
VOTING_ROLES = ("founder", "governor", "admin", "member", "delegated_governor")
PROPOSAL_KINDS = (
    "policy.note",
    "appoint_role",
    "revoke_role",
    "revise_charter",
    "change_governance_mode",
    "board_adjust",
    "content_moderation_policy",
    "dissolve_forum",
)
FORBIDDEN_PROPOSAL_KINDS = ("grant_decrypt", "revive_revoked", "disable_crypto_boundary")
VOTE_CHOICES = ("aye", "nay", "abstain")
FORUM_STATUS = (
    "CREATING",
    "ACTIVE",
    "SUSPENDED",
    "ARCHIVED",
    "DISSOLVING",
    "DISSOLVED",
)
DELEGATION_SCOPES = (
    "moderate_content",
    "approve_members",
    "manage_boards",
    "propose_governance",
)
