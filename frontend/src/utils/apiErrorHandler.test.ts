/**
 * Parse raw Response + backend error json into standard error object
 * @param response fetch Response object (duck type, only read status)
 * @param body parsed json body from backend
 */
type ApiError = {
  message: string;
  detail?: string;
  validationErrors?: Array<{ field: unknown; message: unknown }>;
  isRateLimit?: boolean;
  status?: number;
};

function isStructuredDetail(val: unknown): val is { code: string; message: string } {
  return (
    typeof val === "object" &&
    val !== null &&
    "code" in val &&
    "message" in val
  );
}

function isValidationErrorItem(val: unknown): val is { field: unknown; message: unknown } {
  return (
    typeof val === "object" &&
    val !== null &&
    "field" in val &&
    "message" in val
  );
}

export function parseApiError(res: { status: number }, body: unknown): ApiError {
  const fallback: ApiError = {
    message: "An unexpected error occurred",
    status: res.status,
  };

  if (typeof body !== "object" || body === null) {
    return fallback;
  }

  const data = body as Record<string, unknown>;

  if (res.status === 429) {
    return {
      message: typeof data.message === "string" ? data.message : "Too many requests",
      isRateLimit: true,
      status: res.status,
    };
  }

  let message = fallback.message;
  let detail: string | undefined;
  let validationErrors: Array<{ field: unknown; message: unknown }> | undefined;

  if (typeof data.message === "string") {
    message = data.message;
  }

  if ("detail" in data) {
    const rawDetail = data.detail;
    if (isStructuredDetail(rawDetail)) {
      message = rawDetail.message;
      detail = rawDetail.message;
    } else if (typeof rawDetail === "string") {
      detail = rawDetail;
    }
  }

  if ("errors" in data && Array.isArray(data.errors)) {
    validationErrors = data.errors.filter(isValidationErrorItem);
  }

  return {
    message,
    detail,
    validationErrors,
    status: res.status,
  };
}
