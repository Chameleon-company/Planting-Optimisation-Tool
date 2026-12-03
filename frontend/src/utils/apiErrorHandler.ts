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

/**
 * Parse raw Response + backend error json into standard error object
 * @param response fetch Response object
 * @param body json body returned from backend
 */
export function parseApiError(response: Response, body?: any): ParsedApiError {
  const status = response.status;
  // isRateLimit strictly based on HTTP status code 429, ignore message text
  const isRateLimit = status === 429;

  const validationErrors: ApiValidationError[] = [];
  let message = "An unexpected error occurred";
  let detail: string | undefined = undefined;

  if (body) {
    if (body.message) {
      message = body.message;
    }
    if (body.detail) {
      detail = body.detail;
    }
    // parse validation error array from backend
    if (Array.isArray(body.errors)) {
      body.errors.forEach((err: any) => {
        if (err.field && err.message) {
          validationErrors.push({
            field: err.field,
            message: err.message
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
    isRateLimit
  };
}
