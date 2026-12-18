import { describe, it, expect, vi, beforeEach, type Mock } from "vitest";
import { renderHook, waitFor, act } from "@testing-library/react";
import { useSpeciesMix } from "@/hooks/useSpeciesMix";
import {
  mockSpeciesMix,
  mockNoMix,
  mockNoVpaLinked,
} from "@/components/recommendations/speciesMixMock";

describe("useSpeciesMix Hook", () => {
  beforeEach(() => {
    vi.clearAllMocks();

    localStorage.clear();
    localStorage.setItem("access_token", "fake-token");

    global.fetch = vi.fn();
  });

  it("does not fetch if farmId is empty", () => {
    const { result } = renderHook(() => useSpeciesMix(""));

    expect(global.fetch).not.toHaveBeenCalled();
    expect(result.current.data).toBeNull();
    expect(result.current.isLoading).toBe(false);
    expect(result.current.error).toBeNull();
  });

  it("fetches and returns species mix data successfully", async () => {
    (global.fetch as Mock).mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => mockSpeciesMix,
    });

    const { result } = renderHook(() => useSpeciesMix("101"));

    await waitFor(() => {
      expect(result.current.isLoading).toBe(false);
    });

    expect(global.fetch).toHaveBeenCalledWith(
      expect.stringContaining("/sapling_estimation/101/species-mix"),
      expect.objectContaining({
        method: "GET",
        headers: expect.any(Headers),
      })
    );

    const [, options] = (global.fetch as Mock).mock.calls[0];

    expect(options.headers.get("Authorization")).toBe("Bearer fake-token");
    expect(options.headers.get("Accept")).toBe("application/json");

    expect(result.current.data).toEqual(mockSpeciesMix);
    expect(result.current.error).toBeNull();
  });

  it("handles a no mix response successfully", async () => {
    (global.fetch as Mock).mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => mockNoMix,
    });

    const { result } = renderHook(() => useSpeciesMix("104"));

    await waitFor(() => {
      expect(result.current.isLoading).toBe(false);
    });

    expect(result.current.data).toEqual(mockNoMix);
    expect(result.current.error).toBeNull();
  });

  it("handles a no VPA linked response successfully", async () => {
    (global.fetch as Mock).mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => mockNoVpaLinked,
    });

    const { result } = renderHook(() => useSpeciesMix("105"));

    await waitFor(() => {
      expect(result.current.isLoading).toBe(false);
    });

    expect(global.fetch).toHaveBeenCalledWith(
      expect.stringContaining("/sapling_estimation/105/species-mix"),
      expect.objectContaining({
        method: "GET",
      })
    );

    expect(result.current.data).toEqual(mockNoVpaLinked);
    expect(result.current.error).toBeNull();
  });

  it("handles the loading state while fetching species mix data", async () => {
    let resolveFetch!: (response: Response) => void;

    (global.fetch as Mock).mockReturnValue(
      new Promise<Response>(resolve => {
        resolveFetch = resolve;
      })
    );

    const { result } = renderHook(() => useSpeciesMix("101"));

    expect(result.current.isLoading).toBe(true);

    await act(async () => {
      resolveFetch(
        new Response(JSON.stringify(mockSpeciesMix), {
          status: 200,
        })
      );
    });

    await waitFor(() => {
      expect(result.current.isLoading).toBe(false);
    });

    expect(result.current.data).toEqual(mockSpeciesMix);
  });

  it("handles API errors when fetching species mix data", async () => {
    (global.fetch as Mock).mockResolvedValue({
      ok: false,
      status: 500,
    });

    const { result } = renderHook(() => useSpeciesMix("101"));

    await waitFor(() => {
      expect(result.current.isLoading).toBe(false);
    });

    expect(result.current.error).toBe("Failed to fetch planting plan.");
    expect(result.current.data).toBeNull();
  });

  it("handles network errors when fetching species mix data", async () => {
    (global.fetch as Mock).mockRejectedValue(new Error("Network error"));

    const { result } = renderHook(() => useSpeciesMix("101"));

    await waitFor(() => {
      expect(result.current.isLoading).toBe(false);
    });

    expect(result.current.error).toBe("Network error");
    expect(result.current.data).toBeNull();
  });

  it("fetches new species mix data when farmId changes", async () => {
    (global.fetch as Mock)
      .mockResolvedValueOnce({
        ok: true,
        status: 200,
        json: async () => mockSpeciesMix,
      })
      .mockResolvedValueOnce({
        ok: true,
        status: 200,
        json: async () => mockNoMix,
      });

    const { result, rerender } = renderHook(
      ({ farmId }) => useSpeciesMix(farmId),
      {
        initialProps: { farmId: "101" },
      }
    );

    await waitFor(() => {
      expect(result.current.data).toEqual(mockSpeciesMix);
    });

    rerender({ farmId: "104" });

    await waitFor(() => {
      expect(result.current.data).toEqual(mockNoMix);
    });

    expect(global.fetch).toHaveBeenCalledTimes(2);

    expect(global.fetch).toHaveBeenLastCalledWith(
      expect.stringContaining("/sapling_estimation/104/species-mix"),
      expect.objectContaining({
        method: "GET",
      })
    );

    expect(result.current.isLoading).toBe(false);
    expect(result.current.error).toBeNull();
  });
});
