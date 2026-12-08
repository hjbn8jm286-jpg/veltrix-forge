# Governance Model

## Modes

| Mode | Who proposes governance changes | Who decides |
|------|---------------------------------|-------------|
| founder | founder / admin / delegated `propose_governance` | founder_decide (default) or member_majority for mode change |
| joint | voting-role members | member_majority |
| delegated | within active delegation scopes | per charter |
| hybrid | per-matter rules (configurable) | mix of admin / vote / owner / safety |

## Roles (name ≠ permission)

`founder`, `governor`, `admin`, `moderator`, `member`, `observer`, `auditor`, `delegated_governor`, `agent`

Voting roles: founder, governor, admin, member, delegated_governor.  
Observers cannot vote. Role inheritance must not expand crypto rights.

## Founder bounds

May manage members, boards, rules, admins, content moderation, development decisions **within charter**.  
May **not** obtain private keys or protected plaintext by virtue of founder status alone.
