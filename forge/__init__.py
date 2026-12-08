"""VELTRIX FORGE — autonomous forum genesis (NOT V-Lens PluginForge).

Phase 0/1 host candidate. Reuses FOEDUS Dominium; does not rebuild federation.
"""

__version__ = "0.1.0-forge-genesis"
__product__ = "FORGE"
__not_pluginforge__ = True
__phase__ = "PHASE1-GENESIS"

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
GOVERNANCE = ("founder", "joint", "council", "hybrid", "custom")
ADMISSION = ("open", "approval", "invite", "credential", "fixed")
MEMBER_ROLES = ("founder", "admin", "member", "observer", "agent")
FORUM_STATUS = (
    "CREATING",
    "ACTIVE",
    "SUSPENDED",
    "ARCHIVED",
    "DISSOLVING",
    "DISSOLVED",
)
