# Treaty State Model

`adversaria/models/treaty_fsm.py` — studies FOEDUS lifecycle semantics **without reimplementing Foedus**.

States: proposed → accepted → approved → signed → active ↔ suspended → {expired, revoked, terminated}.

Version mismatch on sign/activate/update/revoke/terminate → `version_uncertain_fail_closed`.

Sensitive cross-domain ops require `status=active` and confirmed local view version.
