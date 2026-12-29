/**
 * Structured error parser for native Fetch responses.
 * See backend/docs/api-error-response-contract-623.md for supported bodies.
 */
export interface ApiValidationError {
  field: string;
  message: string;
}

export interface ParsedApiError {
  status: number;
  message: string;
  code?: string;
  detail?: string;
  validationErrors: ApiValidationError[];
  isRateLimit: boolean;
}

export interface SimpleResponse {
  status: number;
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function usableText(value: unknown): string | undefined {
  return typeof value === "string" && value.trim() ? value : undefined;
}

function validationField(item: Record<string, unknown>): string {
  const field = usableText(item.field);
  if (field !== undefined) {
    return field;
  }

  const location: unknown = item.loc;
  if (
    !Array.isArray(location) ||
    !location.every(part => typeof part === "string" || Number.isInteger(part))
  ) {
    return "";
  }

  return (location[0] === "body" ? location.slice(1) : location).join(".");
}

function parseValidationErrors(value: unknown): ApiValidationError[] {
  if (!Array.isArray(value)) {
    return [];
  }

  const errors: ApiValidationError[] = [];
  for (const item of value) {
    if (
      isRecord(item) &&
      (item.field === undefined || typeof item.field === "string")
    ) {
      const message = usableText(item.message) ?? usableText(item.msg);
      if (message !== undefined) {
        errors.push({ field: validationField(item), message });
      }
    }
  }
  return errors;
}

/** Parse a status and an already-decoded backend error body. */
export function parseApiError(
  response: SimpleResponse,
  body?: unknown
): ParsedApiError {
  const status = response.status;
  const isRateLimit = status === 429;
  const payload = isRecord(body) ? body : undefined;
  const rawDetail = payload?.detail;
  const structuredDetail = isRecord(rawDetail) ? rawDetail : undefined;
  const detail = usableText(rawDetail) ?? usableText(structuredDetail?.message);
  const code = usableText(structuredDetail?.code);

  // The backend can mirror request validation under both detail and errors.
  let validationErrors = parseValidationErrors(rawDetail);
  if (validationErrors.length === 0) {
    validationErrors = parseValidationErrors(payload?.errors);
  }

  const message =
    detail ??
    usableText(validationErrors.map(error => error.message).join(" ")) ??
    usableText(payload?.error) ??
    usableText(payload?.message) ??
    (isRateLimit
      ? "Request failed (HTTP 429)"
      : "An unexpected error occurred");

  return {
    status,
    message,
    code,
    detail,
    validationErrors:
      validationErrors.length > 0
        ? validationErrors
        : parseValidationErrors(structuredDetail?.errors),
    isRateLimit,
  };
}

/** Read a failed Fetch response once, using a safe fallback if JSON is invalid. */
export async function readApiError(
  response: Pick<Response, "status" | "json">
): Promise<ParsedApiError> {
  let body: unknown;
  try {
    body = await response.json();
  } catch {
    return parseApiError(response);
  }
  return parseApiError(response, body);
}
