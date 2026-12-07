/**
 * Structured error parser for fetch-based apiFetch
 * Matches backend error format from issue 606 / 623
 */
export interface ApiValidationError {
  field: string;
  message: string;
}

export interface ParsedApiError {
  status: number;
  message: string;
  detail?: string;
  validationErrors: ApiValidationError[];
  isRateLimit: boolean;
}

export interface SimpleResponse {
  status: number;
}

// 类型守卫
function isString(val: unknown): val is string {
  return typeof val === "string";
}

function isStructuredDetail(
  val: unknown
): val is { code: string; message: string } {
  return (
    typeof val === "object" &&
    val !== null &&
    "code" in val &&
    "message" in val
  );
}

function isValidationErrorItem(
  val: unknown
): val is { field: unknown; message: unknown } {
  return (
    typeof val === "object" &&
    val !== null &&
    "field" in val &&
    "message" in val
  );
}

/**
 * Parse raw Response + backend error json into standard error object
 * @param response fetch Response object (duck type, only read status)
 * @param body json body returned from backend
 */
export function parseApiError(
  response: SimpleResponse,
  body?: unknown
): ParsedApiError {
  const status = response.status;
  const isRateLimit = status === 429;
  const validationErrors: ApiValidationError[] = [];
  let message = "An unexpected error occurred";
  let detail: string | undefined = undefined;

  if (body && typeof body === "object" && body !== null) {
    // 提取 body.message
    if ("message" in body && isString(body.message)) {
      message = body.message;
    }

    // 处理 detail：字符串 / {code,message}
    if ("detail" in body) {
      const rawDetail = body.detail;

      if (isString(rawDetail)) {
        detail = rawDetail;

        // 如果没有外层 message，把 detail 提升为主 message
        if (message === "An unexpected error occurred") {
          message = rawDetail;
        }
      } else if (isStructuredDetail(rawDetail)) {
        detail = rawDetail.message;

        if (message === "An unexpected error occurred") {
          message = rawDetail.message;
        }
      }
    }

    // 校验错误数组
    if ("errors" in body && Array.isArray(body.errors)) {
      body.errors.forEach(err => {
        if (
          isValidationErrorItem(err) &&
          isString(err.field) &&
          isString(err.message)
        ) {
          validationErrors.push({
            field: err.field,
            message: err.message,
          });
        }
      });
    }
  }

  return {
    status,
    message,
    detail,
    validationErrors,
    isRateLimit,
  };
}
