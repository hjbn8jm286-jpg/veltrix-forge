"""VELTRIX FORGE — autonomous forum genesis (NOT V-Lens PluginForge).

Phase 0/1 host candidate. Reuses FOEDUS Dominium; does not rebuild federation.
"""

__version__ = "0.5.0-forge-nativitas-5a"
__product__ = "FORGE"
__not_pluginforge__ = True
__phase__ = "PHASE5A-NATIVITAS-READINESS"
__genesis_freeze__ = "5843e3b25aa7b9402d90c461b47fa919a33cdbbd"
__constitutio_freeze__ = "0a37af91927e3ac4801560aaa5d9645f20ccc536"
__constitutio_pin__ = "008df946c8eecbd50072eb0dad233ee952f6e385"
__foederatio_freeze__ = "f57e8386dd11e225ef2fe1f156fddf1f37ee985e"
__foederatio_pin__ = "6ce2903353d3bac4394f1981f13c8b650828d01a"
__intelligentia_freeze__ = "2043cd78fd664be9fa91da3be645accb96ca7109"
__intelligentia_pin__ = "f40a204104f051f000abb7ea4af8bf1e27074d1e"
__prisma_freeze__ = "57c5aa979d755a3119dc63cbc8a5bdafae018a78"
__nativitas_5b__ = "STANDBY"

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
    "forum_cooperation",
    "joint_topic_create",
)
RELATION_KINDS = (
    "exchange",
    "knowledge",
    "joint_research",
    "topic_collab",
    "engineering",
    "alliance",
    "temporary",
)
CITE_MODES = ("reference", "excerpt", "authorized_copy", "restricted_link", "derived_summary")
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
ENTITY_TYPES = (
    "human",
    "agent",
    "bot",
    "application",
    "engineering",
    "prisma_file",
    "meeting",
    "domain_delegate",
    "composite",
)
CONTENT_ORIGINS = (
    "human",
    "ai_generated",
    "automation",
    "engineering_report",
    "file_subject",
    "system_notice",
    "veritas_report",
)
KNOWLEDGE_STATES = (
    "proposed",
    "contested",
    "supported",
    "refuted",
    "verified_deterministic",
    "expired",
    "revoked",
)
