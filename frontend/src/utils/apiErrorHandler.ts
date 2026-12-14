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
  code?: string; // 新增：保留后端错误码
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
): val is { code: string; message: string; errors?: unknown[] } {
  return (
    typeof val === "object" && val !== null && "code" in val && "message" in val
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
  let code: string | undefined = undefined;

  if (body && typeof body === "object" && body !== null) {
    // 适配 429 顶层 error 字段
    if ("error" in body && isString(body.error)) {
      message = body.error;
    }

    // 提取 body.message
    if ("message" in body && isString(body.message)) {
      message = body.message;
    }

    // 处理 detail：字符串 / {code, message, errors[]}
    if ("detail" in body) {
      const rawDetail = body.detail;

      if (isString(rawDetail)) {
        detail = rawDetail;
        if (message === "An unexpected error occurred") {
          message = rawDetail;
        }
      } else if (isStructuredDetail(rawDetail)) {
        detail = rawDetail.message;
        code = rawDetail.code; // 拿到后端 code，保留给 #606 使用
        if (message === "An unexpected error occurred") {
          message = rawDetail.message;
        }

        // ✅ 重点：detail 里面的校验数组（评审要求）
        if (Array.isArray(rawDetail.errors)) {
          rawDetail.errors.forEach((err) => {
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
    }

    // 保留兜底：如果业务还是返回 body.errors，兼容旧结构
    if ("errors" in body && Array.isArray(body.errors)) {
      body.errors.forEach((err) => {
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
    code,
    detail,
    validationErrors,
    isRateLimit,
  };
}
