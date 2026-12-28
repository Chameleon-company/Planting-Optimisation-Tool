# POT Backend API Error Response Contract

- **Related issues** #623 (backend contract), #585 (parent), #622 (frontend message handling), #587 (shared frontend parser), #606 (user-management approvals)
- **Status** Upstream `master` and SlowAPI 0.1.9 checked. Team review pending.
- **Scope** Existing backend error response shapes and frontend integration expectations.

## 1. Summary

The merged backend returns string `detail` for ordinary HTTP exceptions and selected login and user-management errors, structured arrays for 422 validation, and a top-level `error` string for SlowAPI 429 responses. The merged approval-request endpoints return structured `detail` objects with `code` and `message` for selected 4xx responses. PR #695 proposes applying the same shape to approval submission and related user-management errors.

## 2. Existing error response formats

| Scenario | Status | Response JSON shape | Implementation evidence |
| --- | --- | --- | --- |
| Typical FastAPI `HTTPException`, e.g. invalid credentials / missing resource / forbidden | 400, 401, 403, 404, etc. | `{"detail": "Human-readable error"}` | `backend/src/routers/auth.py`, `backend/src/routers/user.py`, `backend/src/dependencies.py` |
| Request/Pydantic validation | 422 | `{"detail": [{"field": "field_name", "message": "Validation message"}], "errors": [{"field": "field_name", "message": "Validation message"}]}` | Registered handlers in `backend/src/main.py`; password validation assertions in `backend/tests/test_auth.py` |
| Response-model validation | 422 (current handler) | `{"detail": [{"field": "...", "message": "..."}]}` | `ResponseValidationError` handler in `backend/src/main.py` |
| Domain CSV errors | 400 | `{"detail": "Error text"}` | `GlobalWeightsCSVError` / `EpiCSVError` handlers in `backend/src/main.py` |
| Exceeded rate limit (SlowAPI 0.1.9) | 429 | `{"error": "Rate limit exceeded: ..."}` | `backend/src/main.py` registers the SlowAPI handler pinned in `backend/uv.lock`. |
| Exceeded per-account login limit | 429 | `{"detail": "Too many login attempts. Try again later."}` | [Merged login hardening (#683)](https://github.com/Chameleon-company/Planting-Optimisation-Tool/pull/683) |
| Attempt to demote or delete the last active admin through the existing `/users/{id}` routes | 409 | `{"detail": "last_admin"}` | [Merged role-change guard (#672)](https://github.com/Chameleon-company/Planting-Optimisation-Tool/pull/672) and [merged deletion guard (#685)](https://github.com/Chameleon-company/Planting-Optimisation-Tool/pull/685) |
| Approval-request read or decision error | 403, 404, 409 | `{"detail": {"code": "...", "message": "..."}}` | [Merged decision endpoints (#686)](https://github.com/Chameleon-company/Planting-Optimisation-Tool/pull/686) |

The earlier local verification command wrapped `test_slowapi_limiter_on_recommendations` to assert that `GET /recommendations/{farm_id}` returned HTTP 429 with a top-level string `error` beginning with `Rate limit exceeded:`. The command configured an isolated test database and the in-memory limiter with Redis disabled. The local package metadata and lockfile both identify SlowAPI 0.1.9, and the registered handler's source confirms the response shape. Shell history preserves the command. The original output was unavailable for this review. The checked-in recommendations test asserts the status only.

### Example: ordinary HTTP exception

```json
{"detail": "Incorrect username or password"}
```

### Example: structured 422 validation

```json
{
  "detail": [{"field": "password", "message": "Validation failed"}],
  "errors": [{"field": "password", "message": "Validation failed"}]
}
```

The example illustrates the schema. Malformed request JSON uses the same arrays, with `field` set to `body` and `message` set to `Invalid JSON in request body`. [Merged malformed JSON handling (#667)](https://github.com/Chameleon-company/Planting-Optimisation-Tool/pull/667)

### Example: recommendations rate limit

```json
{"error": "Rate limit exceeded: 10 per 1 minute"}
```

The example is derived from the registered handler and the recommendations route's `10/minute` limit. Treat the value as display text because the suffix depends on the limit that was exceeded. The per-account login limit uses the `detail` string shown in the table.

### Merged approval-request endpoints (#686)

Admins can list and read approval requests and approve or reject them under `/approval-requests`. A successful approval or rejection returns HTTP 200 with `ApprovalRequestRead`. The read and decision endpoints return `404 not_found` for a missing request. Decision errors also include `403 own_request` for self-approval and `409 already_decided`, `target_changed` or `last_admin`. The shared admin role check can still return a string `detail` with HTTP 403.

```json
{
  "detail": {
    "code": "own_request",
    "message": "You cannot approve your own request"
  }
}
```

### Proposed approval submission changes (#695)

PR #695 proposes submission for role changes, deactivation and approval as supervisor or admin. An action awaiting a second admin would return HTTP 202 with `ApprovalRequestRead`. A single-active-admin bypass would complete the action immediately and return HTTP 200 with `UserRead`. Clients should treat HTTP 202 as a successful submission awaiting a decision. The proposal adds coded errors on the affected user-management routes, including `400 role_change_separate`, `403 own_credentials_only`, `409 request_pending` and `410 use_deactivate`. It also proposes a structured `403 forbidden` with the message `Only an active admin can do this` when the service's active-admin check rejects a submission or an approval. [Proposed submission changes (#695)](https://github.com/Chameleon-company/Planting-Optimisation-Tool/pull/695) · [#606 API contract](https://github.com/Chameleon-company/Planting-Optimisation-Tool/issues/606#issuecomment-7090965467)

## 3. Recommended frontend handling for #587 and #622

#587 tracks the reusable parser for the native Fetch `Response` used by `apiFetch`. #622 covers preserving backend messages, existing field validation and safe fallbacks in the UI. PR #665 at `b7f804c` reads the top-level `error` string, exposes `detail.code` from a structured error, and derives `isRateLimit` from HTTP status. Remaining compatibility checks include validation arrays supplied only in `detail`, `msg` as a validation fallback, and message precedence when several supported fields are present. [#587 parser PR (#665)](https://github.com/Chameleon-company/Planting-Optimisation-Tool/pull/665) · [Parser source at `b7f804c`](https://github.com/Chameleon-company/Planting-Optimisation-Tool/blob/b7f804c08b2e999872c4bf950094e0ea562c31d0/frontend/src/utils/apiErrorHandler.ts) · [#622](https://github.com/Chameleon-company/Planting-Optimisation-Tool/issues/622)

The parser should preserve a meaningful, safe error message in the following order:

1. `detail` if it is a non-empty string (existing FastAPI HTTP exceptions).
2. **`detail.message` if `detail` is an object with a non-empty string `message`** (merged #686 and proposed #695 responses). Preserve `detail.code` separately as a machine-readable discriminator rather than displaying arbitrary objects.
3. `detail` if it is an array: for each item, use `message` (current POT validation handler), or `msg` (FastAPI-compatible fallback). Include `field` when available; join non-empty messages.
4. `errors` if it is an array, with the same `field` / `message` / `msg` handling, when `detail` is unavailable or unhelpful.
5. `error` if it is a non-empty string (**important for HTTP 429**).
6. Top-level `message` if it is a non-empty string and safe to display.
7. Otherwise use a safe generic fallback, e.g. `Request failed (HTTP 429)`, without exposing response internals.

Set `isRateLimit` from `response.status === 429`, including when the body supplies a custom message or cannot be parsed. Preserve usable rate-limit text and use `Retry-After` only when the header is present and valid. A `detail` object without a valid `message` falls through to the next usable field or the safe fallback.

For non-JSON responses, empty bodies, malformed arrays, unexpected object types and network failures, use a generic fallback rather than throwing a second parsing error. Preserve the correct HTTP status and existing field validation behaviour. Avoid echoing raw stack traces, HTML error pages, secrets or untrusted objects directly to users.

**Compatibility note:** existing frontend utilities use inconsistent shapes. In particular, `frontend/src/utils/speciesApi.ts` already handles `detail` arrays with `field`, `message` and `msg`, and top-level `error`; `frontend/src/utils/usersAPI.ts` primarily reads `detail` and expects `msg` in arrays. The client should not assume that all 422 entries use `msg`, since POT's application-wide handler emits `message`.

## 4. Contract checks / suggested test matrix

| Test case | Expected parsing behaviour |
| --- | --- |
| `400 {"detail":"Bad request"}` | Display `Bad request` |
| `401 {"detail":"Incorrect username or password"}` | Preserve meaningful authentication error |
| `403 {"detail":"The user does not have adequate permissions."}` | Preserve meaningful authorisation error |
| `409 {"detail":"last_admin"}` | Accept the string form for the merged last-admin guard |
| `422 {"detail":[{"field":"password","message":"Invalid value"}],"errors":[...]}` | Display formatted field validation; do not show `[object Object]` |
| `422 {"detail":[{"field":"result.name","message":"Field required"}]}` | Preserve validation entries when only `detail` is present |
| `422 {"detail":[{"loc":["body","name"],"msg":"Field required"}]}` | Handle `msg` as a compatibility fallback |
| `429 {"error":"Rate limit exceeded: 10 per 1 minute"}` | Preserve the message and set `isRateLimit` |
| `429 {"detail":"Too many login attempts. Try again later."}` | Preserve the login message and set `isRateLimit` |
| `429` with an empty or non-JSON body | Use the safe status-aware fallback and set `isRateLimit` |
| **Merged #686:** `403 {"detail":{"code":"own_request","message":"You cannot approve your own request"}}` | Display `detail.message` and preserve `detail.code` for error-specific UI handling |
| **Proposed #695:** `403 {"detail":{"code":"forbidden","message":"Only an active admin can do this"}}` | Display `detail.message` and preserve `detail.code` |
| **Proposed #695:** `409 {"detail":{"code":"request_pending","message":"..."}}` | Display `detail.message` and preserve `detail.code` for error-specific UI handling |
| **Proposed #695:** `202` with `ApprovalRequestRead` | Treat as successful submission awaiting approval in the user-management flow |
| `400 {"message":"Recognised message"}` | Use message if `detail` and `error` are absent |
| `400 {"detail":"Specific error","error":"Other error","message":"Generic message"}` | Display `Specific error` using the documented precedence |
| Unparseable/non-JSON/empty response | Use safe status-aware fallback |

These rows are proposed frontend parsing tests. The local 429 verification command is separate from this matrix.

## 5. Outstanding confirmation items

1. **Validation format.** Confirm whether to keep the duplicated `{field, message}` arrays under `detail` and `errors` as the stable validation contract.
2. **Response validation.** Review whether production responses should expose fewer internal field names and messages. The current handler returns 422.
3. **#695 rollout.** Confirm the additional coded errors and pending-approval 202 handling when submission is merged.

## 6. Handoff to frontend

Use this contract and the test matrix for the #587 shared parser and #622 integration. Support the merged 422 and 429 shapes and the structured errors from the approval decision endpoints. The #606 user-management integration owns the proposed #695 HTTP 202 success flow.

## 7. Source files

- [`backend/src/main.py`](../src/main.py)
- [`backend/src/routers/approval_requests.py`](../src/routers/approval_requests.py)
- [`backend/src/routers/auth.py`](../src/routers/auth.py)
- [`backend/src/routers/recommendation.py`](../src/routers/recommendation.py)
- [`backend/src/routers/user.py`](../src/routers/user.py)
- [`backend/src/dependencies.py`](../src/dependencies.py)
- [`backend/src/services/approval_requests.py`](../src/services/approval_requests.py)
- [`backend/tests/test_approval_requests.py`](../tests/test_approval_requests.py)
- [`backend/tests/test_auth.py`](../tests/test_auth.py)
- [`backend/tests/test_rate_limiting.py`](../tests/test_rate_limiting.py)
- [`backend/uv.lock`](../uv.lock)
- [`frontend/src/utils/apiFetch.ts`](../../frontend/src/utils/apiFetch.ts)
- [`frontend/src/utils/speciesApi.ts`](../../frontend/src/utils/speciesApi.ts)
- [`frontend/src/utils/usersAPI.ts`](../../frontend/src/utils/usersAPI.ts)
- [SlowAPI 0.1.9 `_rate_limit_exceeded_handler`](https://github.com/laurentS/slowapi/blob/v0.1.9/slowapi/extension.py#L75-L86)
- GitHub issues [#623](https://github.com/Chameleon-company/Planting-Optimisation-Tool/issues/623), [#585](https://github.com/Chameleon-company/Planting-Optimisation-Tool/issues/585), [#587](https://github.com/Chameleon-company/Planting-Optimisation-Tool/issues/587), [#622](https://github.com/Chameleon-company/Planting-Optimisation-Tool/issues/622), and [#606](https://github.com/Chameleon-company/Planting-Optimisation-Tool/issues/606)
