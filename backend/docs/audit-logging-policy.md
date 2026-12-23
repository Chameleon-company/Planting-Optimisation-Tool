# POT Audit Logging Policy

**Related GitHub issues:** #588 (policy), #447 (audit logging expansion), #606 (two-admin approval), #647 (farmer privacy design), #650 (privacy enforcement)

**Status:** The Project Lead approved the baseline in PR #626. On 15 December 2026 the Product Owner confirmed the two retention rules in section 5. Other retention periods remain open.

**Scope:** Audit-log event selection, sensitive-data exclusions, retention, access and integrity. This document does not implement backend changes.

## 1. Existing implementation and context

The current backend includes:

- `backend/src/models/audit_log.py`: `AuditLog` with `id`, `user_id` (required foreign key to `users.id`), `event_type`, free-text `details`, and UTC `timestamp`.
- `backend/src/services/authentication.py`: `log_audit_event(...)` creates an `AuditLog` entry and commits it.
- `backend/src/routers/user.py`: audit entries for user creation (`user_create`), user approval (`user_approve`) and pending-user rejection (`user_reject`). These entries include email addresses in `details`. Role changes use internal IDs and a bypass flag.
- `backend/src/services/user.py`: the legacy `DELETE /users/{id}` route still calls `delete_user` to hard-delete accounts. The pending-registration rejection route uses the same helper but lacks the #606 check for a pending approval request.
- `backend/tests/test_audit_logging.py`: tests that user creation creates an audit record.
- `backend/src/routers/auth.py`: logs successful logins, known-account login failures, registration, email verification and password-reset events. Unknown-account failures go to application logs only.
- `backend/src/services/approval_requests.py`: records approval decisions and resulting changes. Approved deactivation sets `is_active` to false and logs `user_deactivate`.
- `backend/src/routers/farm.py`: records baseline tree count updates. Coverage of other farm changes remains unverified.
- `CONTRIBUTING.md`: instructs contributors to remove identifying personal information and secrets from comments or logs.

The model documentation describes audit records as append-only. **That describes the intended policy, not proof of database-level immutability or a configured retention mechanism.** The current `details` field is unstructured, so adding new events without a common convention could increase privacy risks.

## 2. Events to log

Record meaningful security and accountability events, including successful and unsuccessful attempts where practical. The following requirements apply subject to the actor rules in section 3.

| Area | Required events | Minimum outcome/detail |
| --- | --- | --- |
| Login and access | Login success and failure, security-relevant access events | Event type; outcome; actor ID when known; UTC timestamp |
| Account lifecycle | Registration, email verification, password-reset request and completion | Event type; outcome; user ID when known; UTC timestamp |
| User management | Create, approve, reject a pending registration, change role or deactivate an account | Actor ID, target ID where appropriate, action, outcome, UTC timestamp |
| Approval workflow (#606) | `approval_requested`, `approval_approved`, `approval_rejected`, `approval_withdrawn`, `approval_bypass` | Internal actor, target and request IDs, decision, bypass indicator |
| Scoring and configuration | Changes to scoring parameters, thresholds and exclusion rules | Actor ID, setting or rule code, outcome, UTC timestamp |
| Farm records | Changes to farm records, including changes made by import | Actor ID, action, safe internal farm reference where needed, outcome, UTC timestamp |
| Security-relevant denials | Unauthorised or rejected privileged actions | Event type; outcome; safe internal references only |

Only administrators may change the **0.8 suitability threshold**, **10-tree minimum** or **spare percentage**. Record every such change in the audit log. Use a bounded code to identify the setting without copying the configuration payload.

Routine page views, sensitive business payloads, high-volume diagnostic records and normal non-security operations should **not** be copied into the security audit log by default. Additional events should be justified by a specific use case and approved before implementation.

Under the [#606 API contract](https://github.com/Chameleon-company/Planting-Optimisation-Tool/issues/606#issuecomment-7090965467), approving a supervisor or administrator, changing a role or deactivating an account requires a second administrator. Log the action when it runs (`user_approve`, `role_change` or `user_deactivate`). Rejecting an approval request leaves the target account unchanged. Rejection by the requester counts as withdrawal.

With exactly one active administrator, a new eligible action runs immediately with an approved request marked `is_bypass=true` and an `approval_bypass` event. Never allow self-approval of a pending request or demotion or deactivation of the last active administrator. Support logging these denials without exposing secrets.

## 3. Minimum record fields

Use the existing schema where feasible. Each event must use the following conventions:

- **Actor:** stable internal `user_id` if an authenticated actor exists.
- **Type:** controlled `event_type` identifier, e.g. `role_change` or `login_failed`.
- **Timestamp:** UTC timestamp.
- **Details:** use bounded codes for the action and outcome. Include only the internal references, setting or rule codes and bypass indicators needed for the event.

Avoid unvalidated, user-supplied or arbitrary free-text content.

**Actor identification:** `AuditLog.user_id` remains required. Failed logins for known accounts use the existing user ID. Failed logins for unknown accounts use sanitised application logs only, unless a separately approved schema change permits a missing `user_id`. Never invent an actor ID.

**Account lifecycle under #606.** Deactivate established accounts to preserve audit references. The contract replaces `DELETE /users/{id}` with `POST /users/{id}/deactivate` and requires `410 use_deactivate` for administrators calling the old route. Only rejection of a pending registration via `POST /users/{id}/reject` permits a single administrator to hard-delete that registration. If an approval request is pending, reject the operation with `409 request_pending`.

## 4. Sensitive data and personal-information exclusions

**Do not record:**

- Plaintext passwords, password hashes, PINs or security answers.
- JWTs, access/refresh tokens, password-reset and email-verification tokens, session credentials or secret values.
- API keys, application secrets, `Authorization`/`Cookie` header values.
- Complete request/response bodies, login forms, reset/verification links, or error traces containing submitted secrets.
- Email addresses, personal names, private personal information, sensitive farm-owner datasets or unnecessary location data.
- Farmer names, TreeO2 farmer IDs, any other farmer identifiers or **any other farmer details**. This applies to every audit field, including `details`, even for administrators and during creation, updates or imports. Never copy farmer data from before-and-after values. An internal application user ID identifies the actor and must never be replaced by a farmer ID.

Existing entries generated by user-management code contain email addresses in `details`. Future events must use minimised descriptions. Existing email-containing records require separate maintenance as agreed for #447. Do not silently rewrite historical audit records.

Avoid logging raw error messages or validation payloads that might echo client-submitted content. If additional context is necessary, use an explicitly reviewed allowlist of fields.

## 5. Retention and disposal

The Product Owner confirmed the following rules on 15 December 2026.

| Audit event | Retention |
| --- | --- |
| Login and access events | 180 days from the UTC event timestamp. |
| Changes to scoring parameters, thresholds, exclusion rules and farm records | Lifetime of the programme, with no routine purge. |

**Open decisions.** The Product Owner still needs to set retention for account lifecycle, user management, approval workflow (including bypasses) and any other events outside these two categories. Confirm which denials qualify as access events before assigning them a period. There is no default retention period.

**Disposal.** The MVP must not automatically purge audit logs. The 180-day period does not trigger automatic deletion or authorise manual deletion. Preserve records required for active security investigations or approved holds. Any future disposal process, including at programme end, requires separate authorisation, documentation and review covering privacy obligations and backup retention. The Project Lead designates the operational owner in the handover notes.

## 6. Integrity, access and monitoring

- Treat audit records as **append-only during normal application operation**.
- Do not expose individual record edit/delete operations through ordinary API or user interfaces.
- Restrict audit-log read access to administrators only, following the approved Project Lead decision.
- Protect access to underlying tables, application logs and backups with least-privilege roles.
- Any retention-based purge or incident-preservation operation must be separately controlled and documented.
- Review sensitive administrative actions and #606 bypass events as part of operational monitoring.
- Audit activity should not be publicly posted in GitHub issue comments or PRs when it contains identifying or security-sensitive records.

## 7. Implementation and acceptance boundaries

Issue #588 defines policy only. Section 1 describes partial implementation. This document does not change event coverage, administrator permissions, transaction handling, database constraints, audit history or retention enforcement. Known gaps include email addresses in audit entries, the legacy account deletion route and the missing rejection safeguard in section 1.

**Pending registration rejection.** A `user_register` audit entry can already reference the pending account through the `AuditLog.user_id` foreign key to `users.id`. That reference may prevent hard deletion when an administrator rejects the registration. Preserve audit history and leave resolution to #606 and #447. This policy changes neither application behaviour nor database constraints.

Issue #447 covers audit logging expansion. Approval events under #606 must distinguish single-admin bypasses. Farmer visibility rules under #647 and enforcement under #650 do not permit farmer details in audit records. Implementation and testing of those controls are separate from this policy.

**Policy review acceptance:**

1. The policy identifies required events, including mandatory auditing and administrator-only changes for all three settings in section 2.
2. It assigns 180 days to login and access events and programme-lifetime retention without routine purge to the changes in section 5. Other periods remain open.
3. It prohibits automatic purging in the MVP and defines preservation and disposal controls.
4. It requires administrator-only audit reads, append-only normal operations and minimised records that exclude all farmer details and secrets.
5. It distinguishes approved decisions from current coverage, historical records and implementation gaps.

## 8. Decision history

### Project Lead, 4 December 2026

[Stuart’s decisions](https://github.com/Chameleon-company/Planting-Optimisation-Tool/pull/626#pullrequestreview-6182805466) and [approval of PR #626](https://github.com/Chameleon-company/Planting-Optimisation-Tool/pull/626#pullrequestreview-6214130983) established the following baseline.

| Decision | Approved direction |
| --- | --- |
| Retention | Section 5 supersedes the proposed 180-day default. No automatic purge in the MVP. |
| Read access | Administrator-only. |
| Data minimisation | Use internal user IDs and bounded event codes. Do not record emails or personal names in future audit events. |
| Unauthenticated events | Known-account failed logins use the existing user ID. Unknown-account failures use sanitised application logs while `user_id` remains required. Never invent an actor ID. |
| Account lifecycle | Deactivate established accounts using `is_active` (#632) to preserve historical references. The #606 pending-registration exception is described in section 3. |
| Existing records | Handle existing email-containing audit entries through a separate maintenance task under #447. Do not silently rewrite historical records. |
| Ownership | The Project Lead approves the policy and names an operational owner in the handover notes. The original review required Product Owner confirmation before loading real data. Section 5 records the confirmed rules and remaining decisions. |

### Product Owner, 15 December 2026

The Product Owner replaced the proposed default with the two retention rules in section 5 and confirmed no automatic purge in the MVP. Changes to the 0.8 suitability threshold, 10-tree minimum and spare percentage require administrator privileges and an audit entry. All farmer details, including names and TreeO2 farmer IDs, are excluded. The other Project Lead decisions remain in force.

---

### Source references

- [`backend/src/models/audit_log.py`](../src/models/audit_log.py)
- [`backend/src/services/authentication.py`](../src/services/authentication.py)
- [`backend/src/routers/user.py`](../src/routers/user.py)
- [`backend/src/services/user.py`](../src/services/user.py)
- [`backend/src/routers/auth.py`](../src/routers/auth.py)
- [`backend/src/services/approval_requests.py`](../src/services/approval_requests.py)
- [`backend/src/routers/farm.py`](../src/routers/farm.py)
- [`backend/tests/test_audit_logging.py`](../tests/test_audit_logging.py)
- [`CONTRIBUTING.md`](../../CONTRIBUTING.md)
- GitHub issues [#588](https://github.com/Chameleon-company/Planting-Optimisation-Tool/issues/588), [#447](https://github.com/Chameleon-company/Planting-Optimisation-Tool/issues/447), [#606](https://github.com/Chameleon-company/Planting-Optimisation-Tool/issues/606), [#647](https://github.com/Chameleon-company/Planting-Optimisation-Tool/issues/647), [#650](https://github.com/Chameleon-company/Planting-Optimisation-Tool/issues/650)
