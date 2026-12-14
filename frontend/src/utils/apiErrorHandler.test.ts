import { parseApiError, SimpleResponse } from "./apiErrorHandler";

describe("parseApiError", () => {
  const baseResponse: SimpleResponse = { status: 400 };

  test("returns default message when body is undefined", () => {
    const result = parseApiError(baseResponse, undefined);

    expect(result.status).toBe(400);
    expect(result.message).toBe("An unexpected error occurred");
    expect(result.validationErrors).toEqual([]);
    expect(result.isRateLimit).toBe(false);
  });

  test("reads top-level message from error body", () => {
    const body = { message: "Request input invalid" };
    const result = parseApiError(baseResponse, body);

    expect(result.message).toBe("Request input invalid");
  });

  test("uses string detail as main message when top-level message is missing default", () => {
    const body = { detail: "Token expired" };
    const result = parseApiError(baseResponse, body);

    expect(result.message).toBe("Token expired");
    expect(result.detail).toBe("Token expired");
  });

  test("handles structured detail object {code,message}", () => {
    const body = {
      detail: { code: "ERR_AUTH", message: "Permission denied" },
    };
    const result = parseApiError(baseResponse, body);

    expect(result.message).toBe("Permission denied");
    expect(result.detail).toBe("Permission denied");
    expect(result.code).toBe("ERR_AUTH");
  });

  test("parses validation errors array from body.errors", () => {
    const body = {
      message: "Validation failed",
      errors: [
        { field: "email", message: "Invalid email format" },
        { field: "password", message: "Password too short" },
      ],
    };
    const result = parseApiError(baseResponse, body);

    expect(result.validationErrors.length).toBe(2);
    expect(result.validationErrors[0].field).toBe("email");
    expect(result.validationErrors[1].message).toBe("Password too short");
  });

  test("sets isRateLimit true for status 429 and reads top-level error text", () => {
    const rateLimitResp: SimpleResponse = { status: 429 };
    const body = { error: "Too many requests, please retry later" };
    const result = parseApiError(rateLimitResp, body);

    expect(result.isRateLimit).toBe(true);
    expect(result.message).toBe("Too many requests, please retry later");
  });

  test("ignores malformed validation error items", () => {
    const body = {
      errors: [
        { field: 123, message: "bad field type" },
        { field: "name", message: "Name required" },
      ],
    };
    const result = parseApiError(baseResponse, body);

    expect(result.validationErrors.length).toBe(1);
    expect(result.validationErrors[0].field).toBe("name");
  });

  test("reads validation errors nested inside detail object", () => {
    const body = {
      detail: {
        code: "VALIDATION_FAILED",
        message: "Invalid input",
        errors: [
          { field: "username", message: "Username is required" },
        ],
      },
    };
    const result = parseApiError(baseResponse, body);

    expect(result.code).toBe("VALIDATION_FAILED");
    expect(result.message).toBe("Invalid input");
    expect(result.validationErrors.length).toBe(1);
    expect(result.validationErrors[0].field).toBe("username");
  });

  test("safe when body is not an object (non-JSON case)", () => {
    const result = parseApiError(baseResponse, "plain text error");
    expect(result.message).toBe("An unexpected error occurred");
    expect(result.validationErrors).toEqual([]);
  });
});
