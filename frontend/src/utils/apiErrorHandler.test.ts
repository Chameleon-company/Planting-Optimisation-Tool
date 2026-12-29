import { describe, expect, test, vi } from "vitest";

import { parseApiError, readApiError } from "./apiErrorHandler";
import type { SimpleResponse } from "./apiErrorHandler";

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
        errors: [{ field: "username", message: "Username is required" }],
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

  test("normalizes a detail-only validation array with mixed entry shapes", () => {
    const result = parseApiError(
      { status: 422 },
      {
        detail: [
          { field: "result.name", message: "Name required", msg: "Ignored" },
          { loc: ["body", "items", 0, "label"], msg: "Label required" },
          { message: " ", msg: "Invalid value" },
          { loc: ["query", {}], message: "Invalid filter" },
          { field: "unused", message: 42 },
          null,
        ],
      }
    );

    expect(result.validationErrors).toEqual([
      { field: "result.name", message: "Name required" },
      { field: "items.0.label", message: "Label required" },
      { field: "", message: "Invalid value" },
      { field: "", message: "Invalid filter" },
    ]);
    expect(result.message).toBe(
      "Name required Label required Invalid value Invalid filter"
    );
  });

  test("displays mirrored detail and errors arrays only once", () => {
    const result = parseApiError(
      { status: 422 },
      {
        detail: [{ field: "name", message: "Name required" }],
        errors: [{ field: "name", message: "Name required" }],
      }
    );

    expect(result.validationErrors).toEqual([
      { field: "name", message: "Name required" },
    ]);
    expect(result.message).toBe("Name required");
  });

  test("falls back to errors when detail has no usable validation messages", () => {
    const result = parseApiError(
      { status: 422 },
      {
        detail: [{ message: " " }, { msg: false }],
        errors: [{ field: "name", msg: "Name required" }],
        error: "Less specific",
      }
    );

    expect(result.validationErrors).toEqual([
      { field: "name", message: "Name required" },
    ]);
    expect(result.message).toBe("Name required");
  });

  test.each([
    [{ code: 123, message: "Request denied" }, "Request denied", undefined],
    [{ code: " ", message: "Request denied" }, "Request denied", undefined],
    [{ code: "own_request", message: ["Invalid"] }, "Fallback", "own_request"],
    [{ code: "own_request", message: " " }, "Fallback", "own_request"],
  ])(
    "validates structured fields independently for %j",
    (detail, message, code) => {
      const result = parseApiError(baseResponse, { detail, error: "Fallback" });

      expect(result.message).toBe(message);
      expect(result.code).toBe(code);
      expect(result.detail).toBe(message === "Fallback" ? undefined : message);
    }
  );

  test.each([
    [{ detail: "Specific", error: "Other", message: "Generic" }, "Specific"],
    [
      {
        detail: { code: "own_request", message: "Specific" },
        errors: [{ message: "Validation" }],
        error: "Other",
        message: "Generic",
      },
      "Specific",
    ],
    [
      {
        detail: [{ message: "Specific" }],
        errors: [{ message: "Other" }],
        error: "Other",
        message: "Generic",
      },
      "Specific",
    ],
    [{ detail: " ", error: "Other", message: "Generic" }, "Other"],
    [
      {
        detail: { errors: [{ message: "Nested validation" }] },
        error: "Backend error",
      },
      "Backend error",
    ],
    [{ detail: {}, error: 123, message: "Generic" }, "Generic"],
    [{ detail: " ", error: [], message: "\t" }, "An unexpected error occurred"],
  ])("uses the first meaningful message for %j", (body, message) => {
    expect(parseApiError(baseResponse, body).message).toBe(message);
  });

  test("keeps the per-account login throttle message", () => {
    const result = parseApiError(
      { status: 429 },
      { detail: "Too many login attempts. Try again later." }
    );

    expect(result.message).toBe("Too many login attempts. Try again later.");
    expect(result.isRateLimit).toBe(true);
  });
});

describe("readApiError", () => {
  test("decodes the failure body once and retains status and rate-limit text", async () => {
    const response = new Response(
      JSON.stringify({ error: "Rate limit exceeded: 10 per 1 minute" }),
      { status: 429, headers: { "Content-Type": "application/json" } }
    );
    const json = vi.spyOn(response, "json");

    await expect(readApiError(response)).resolves.toMatchObject({
      status: 429,
      message: "Rate limit exceeded: 10 per 1 minute",
      isRateLimit: true,
    });
    expect(json).toHaveBeenCalledTimes(1);
  });

  test.each([
    ["empty", null, "application/json"],
    ["malformed JSON", "{", "application/json"],
    ["plain text", "Service unavailable", "text/plain"],
    ["HTML", "<html>Service unavailable</html>", "text/html"],
  ])("uses a safe fallback for a %s body", async (_, body, contentType) => {
    const response = new Response(body, {
      status: 503,
      headers: { "Content-Type": contentType },
    });

    await expect(readApiError(response)).resolves.toMatchObject({
      status: 503,
      message: "An unexpected error occurred",
      validationErrors: [],
      isRateLimit: false,
    });
  });

  test("identifies throttling even when no body is available", async () => {
    await expect(
      readApiError(new Response(null, { status: 429 }))
    ).resolves.toMatchObject({
      status: 429,
      message: "Request failed (HTTP 429)",
      isRateLimit: true,
    });
  });
});
