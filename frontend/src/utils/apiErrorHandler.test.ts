import { describe, it, expect } from '@jest/globals';
import { parseApiError } from './errorHandler';

describe('parseApiError', () => {
  it('should set isRateLimit true when status is 429', () => {
    const response = { status: 429 } as Response;
    const body = { message: "Too many requests" };
    const result = parseApiError(response, body);
    expect(result.isRateLimit).toBe(true);
    expect(result.status).toBe(429);
  });

  it('should set isRateLimit false for other status codes', () => {
    const response = { status: 400 } as Response;
    const body = { message: "Bad request", detail: "Input invalid" };
    const result = parseApiError(response, body);
    expect(result.isRateLimit).toBe(false);
    expect(result.detail).toBe("Input invalid");
  });

  it('should parse validation error array correctly', () => {
    const response = { status: 400 } as Response;
    const body = {
      message: "Validation failed",
      errors: [
        { field: "email", message: "Invalid email format" },
        { field: "name", message: "Name is required" }
      ]
    };
    const result = parseApiError(response, body);
    expect(result.validationErrors.length).toBe(2);
    expect(result.validationErrors[0].field).toBe("email");
  });

  it('should use default message when body is empty', () => {
    const response = { status: 500 } as Response;
    const result = parseApiError(response);
    expect(result.message).toBe("An unexpected error occurred");
  });
});
