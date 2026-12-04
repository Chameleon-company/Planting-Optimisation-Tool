import { describe, it, expect } from "vitest";
import { parseApiError } from "./apiErrorHandler";

describe("parseApiError", () => {
  it("should export as a function", () => {
    expect(parseApiError).toBeTypeOf("function");
  });

  it("uses standard string detail as main message when no other message exists", () => {
    const res = { status: 400 };
    const body = {
      detail: "Field value is invalid",
    };
    const result = parseApiError(res, body);
    expect(result.message).toBe("Field value is invalid");
    expect(result.detail).toBe("Field value is invalid");
  });

  it("uses structured detail {code,message}", () => {
    const res = { status: 400 };
    const body = {
      detail: {
        code: "VALIDATION_FAILED",
        message: "Structured error message",
      },
    };
    const result = parseApiError(res, body);
    expect(result.message).toBe("Structured error message");
    expect(result.detail).toBe("Structured error message");
  });

  it("reads validation error array", () => {
    const res = { status: 400 };
    const body = {
      message: "Validation failed",
      errors: [
        { field: "name", message: "Name is required" },
        { field: "amount", message: "Must be positive" },
      ],
    };
    const result = parseApiError(res, body);
    expect(result.message).toBe("Validation failed");
    expect(result.validationErrors).toHaveLength(2);
  });

  it("marks 429 as rate limit with custom message", () => {
    const res = { status: 429 };
    const body = {
      message: "Too many requests, please retry later",
    };
    const result = parseApiError(res, body);
    expect(result.isRateLimit).toBe(true);
    expect(result.message).toBe("Too many requests, please retry later");
  });

  it("returns fallback for empty body", () => {
    const res = { status: 500 };
    const result = parseApiError(res, undefined);
    expect(result.message).toBe("An unexpected error occurred");
  });

  it("returns fallback for malformed / non-JSON body", () => {
    const res = { status: 500 };
    const result = parseApiError(res, "not an object");
    expect(result.message).toBe("An unexpected error occurred");
  });

  it("keeps body.message when it already exists, even with detail present", () => {
    const res = { status: 400 };
    const body = {
      message: "Request failed",
      detail: "extra detail info",
    };
    const result = parseApiError(res, body);
    expect(result.message).toBe("Request failed");
    expect(result.detail).toBe("extra detail info");
  });
});
