import { afterEach, describe, expect, it, vi } from "vitest";
import { getAllSpecies } from "../utils/speciesApi";

describe("Species API error handling", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("preserves a structured backend error message", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        new Response(
          JSON.stringify({
            detail: {
              code: "RATE_LIMITED",
              message: "Too many requests. Please try again later.",
            },
          }),
          {
            status: 429,
            headers: {
              "Content-Type": "application/json",
            },
          }
        )
      )
    );

    await expect(getAllSpecies("test-token")).rejects.toThrow(
      "Too many requests. Please try again later."
    );
  });
});
