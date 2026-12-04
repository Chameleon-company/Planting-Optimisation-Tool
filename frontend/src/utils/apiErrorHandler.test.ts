import { describe, it, expect } from "vitest";
import { apiErrorHandler } from "./apiErrorHandler";

describe("apiErrorHandler", () => {
  it("should export as a function", () => {
    expect(apiErrorHandler).toBeTypeOf("function");
  });
});
