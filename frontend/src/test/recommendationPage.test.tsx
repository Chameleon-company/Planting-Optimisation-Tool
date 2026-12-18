// @vitest-environment jsdom
import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen } from "@testing-library/react";
import { HelmetProvider } from "react-helmet-async";
import UserEvent from "@testing-library/user-event";

import RecommendationPage from "@/pages/RecommendationPage";

// Mock the custom hook
vi.mock("@/hooks/useRecommendations", () => ({
  useRecommendations: vi.fn(),
}));

import { useRecommendations } from "@/hooks/useRecommendations";

describe("RecommendationPage Integration", () => {
  const mockDownload = vi.fn().mockResolvedValue(undefined);
  const mockDownloadDocx = vi.fn().mockResolvedValue(undefined);

  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("does not show tables before a search has been performed", () => {
    vi.mocked(useRecommendations).mockReturnValue({
      recs: [],
      excludes: [],
      isLoading: false,
      hasSearched: false,
      error: null,
      downloadPdf: mockDownload,
      downloadDocx: mockDownloadDocx,
    });

    render(
      <HelmetProvider>
        <RecommendationPage />
      </HelmetProvider>
    );

    expect(
      screen.getByText(/Agroforestry Recommendations/i)
    ).toBeInTheDocument();
    // Tables should not be present yet
    expect(screen.queryByText("Top Fit Species")).not.toBeInTheDocument();
    expect(
      screen.queryByRole("heading", { name: "Planting overview" })
    ).not.toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: "Planting Plan" })
    ).not.toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: "Species Recommendations" })
    ).not.toBeInTheDocument();
  });

  it("shows the download button when recommendations are found", () => {
    vi.mocked(useRecommendations).mockReturnValue({
      recs: [
        {
          species_id: 1,
          score_mcda: 0.9,
          rank_overall: 1,
          species_common_name: "Tree",
          species_name: "S",
          key_reasons: [],
        },
      ],
      excludes: [],
      isLoading: false,
      hasSearched: true,
      error: null,
      downloadPdf: mockDownload,
      downloadDocx: mockDownloadDocx,
    });

    render(
      <HelmetProvider>
        <RecommendationPage />
      </HelmetProvider>
    );

    const downloadBtn = screen.getByRole("button", {
      name: /Download Report/i,
    });
    expect(downloadBtn).toBeInTheDocument();
  });

  it.each(["PDF", "DOCX"] as const)(
    "downloads %s when the dropdown option is clicked",
    async format => {
      const user = UserEvent.setup();

      vi.mocked(useRecommendations).mockReturnValue({
        recs: [
          {
            species_id: 1,
            score_mcda: 0.9,
            rank_overall: 1,
            species_common_name: "Tree",
            species_name: "S",
            key_reasons: [],
          },
        ],
        excludes: [],
        isLoading: false,
        hasSearched: true,
        error: null,
        downloadPdf: mockDownload,
        downloadDocx: mockDownloadDocx,
      });

      render(
        <HelmetProvider>
          <RecommendationPage />
        </HelmetProvider>
      );

      const downloadBtn = screen.getByRole("button", {
        name: /Download Report/i,
      });

      await user.click(downloadBtn);

      expect(downloadBtn).toHaveAttribute("aria-expanded", "true");

      const formatBtn = screen.getByRole("button", {
        name: `Download ${format}`,
      });

      await user.click(formatBtn);

      if (format === "PDF") {
        expect(mockDownload).toHaveBeenCalledTimes(1);
        expect(mockDownloadDocx).not.toHaveBeenCalled();
      } else {
        expect(mockDownloadDocx).toHaveBeenCalledTimes(1);
        expect(mockDownload).not.toHaveBeenCalled();
      }

      expect(downloadBtn).toHaveAttribute("aria-expanded", "false");

      expect(
        screen.queryByRole("button", {
          name: `Download ${format}`,
        })
      ).not.toBeInTheDocument();
    }
  );

  it("splits data into Top Fit and Cautionary tables based on score", async () => {
    const user = UserEvent.setup();
    vi.mocked(useRecommendations).mockReturnValue({
      recs: [
        {
          species_id: 1,
          score_mcda: 0.85,
          rank_overall: 1,
          species_common_name: "Top Tree",
          species_name: "",
          key_reasons: [],
        },
        {
          species_id: 2,
          score_mcda: 0.6,
          rank_overall: 2,
          species_common_name: "Cautious Tree",
          species_name: "",
          key_reasons: [],
        },
      ],
      excludes: [],
      isLoading: false,
      hasSearched: true,
      error: null,
      downloadPdf: mockDownload,
      downloadDocx: mockDownloadDocx,
    });

    render(
      <HelmetProvider>
        <RecommendationPage />
      </HelmetProvider>
    );

    await user.click(
      screen.getByRole("button", {
        name: /Species Recommendations/i,
      })
    );

    // Get the heading, then step up to its parent wrapper, and then up to the main card container
    const topFitHeading = screen.getByRole("heading", {
      name: "Top Fit Species",
    });
    const topFitSection = topFitHeading.parentElement?.parentElement;

    expect(topFitSection).toHaveTextContent("Top Tree");
    expect(topFitSection).not.toHaveTextContent("Cautious Tree");

    // Do the same for the Cautionary table
    const cautHeading = screen.getByRole("heading", {
      name: "Cautionary Species",
    });
    const cautSection = cautHeading.parentElement?.parentElement;

    expect(cautSection).toHaveTextContent("Cautious Tree");
  });

  it("updates search state when user interacts with input", async () => {
    const user = UserEvent.setup();

    vi.mocked(useRecommendations).mockReturnValue({
      recs: [],
      excludes: [],
      isLoading: false,
      hasSearched: false,
      error: null,
      downloadPdf: mockDownload,
      downloadDocx: mockDownloadDocx,
    });

    render(
      <HelmetProvider>
        <RecommendationPage />
      </HelmetProvider>
    );

    const input = screen.getByRole("textbox");
    await user.type(input, "99");

    expect(input).toHaveValue("99");
  });
});
