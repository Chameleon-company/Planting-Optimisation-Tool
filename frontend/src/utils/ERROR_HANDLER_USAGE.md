# Shared API error handling

Use `readApiError` on a failed Fetch response before reading its body. It
returns the HTTP status, a display message, an optional backend code, validation
entries, and the status-based `isRateLimit` flag. Empty, malformed, and non-JSON
bodies use a safe fallback.

```ts
import { apiFetch } from "./apiFetch";
import { readApiError } from "./apiErrorHandler";

async function loadApprovalRequest(id: number) {
  const response = await apiFetch(`/approval-requests/${id}`);

  if (!response.ok) {
    const failure = await readApiError(response);
    // Standard Error for existing callers, with metadata for the UI.
    throw Object.assign(new Error(failure.message), failure);
  }

  return response.json();
}
```

Display the error's `message` as text. Use `code` for approval-specific behavior
and `validationErrors` for field feedback. Each validation entry has a
`message` and a `field`, which is empty when the backend supplies no usable
field path. Use `isRateLimit` for throttling behavior even if the body is
unavailable.

If a caller already decoded the body, pass it to the synchronous parser:

```ts
import { parseApiError } from "./apiErrorHandler";

const failure = parseApiError(
  { status: 403 },
  {
    detail: {
      code: "own_request",
      message: "You cannot approve your own request",
    },
  }
);
// failure.message is display text. failure.code is "own_request".
```

The [backend contract](../../../backend/docs/api-error-response-contract-623.md)
documents the response shapes and message precedence.
