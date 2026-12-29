import { useState, useEffect } from "react";
import { apiFetchUrl } from "../utils/apiFetch";

export interface Recommendation {
  species_id: number;
  rank_overall: number;
  species_common_name: string;
  species_name: string;
  score_mcda: number;
  key_reasons: string[];
}

export interface ExcludedSpecies {
  id: number;
  species_common_name: string;
  species_name: string;
  reasons: string[];
}

export function useRecommendations(farmId: string) {
  const [recs, setRecs] = useState<Recommendation[]>([]);
  const [excludes, setExcludes] = useState<ExcludedSpecies[]>([]);
  const [isLoading, setIsLoading] = useState(false);
  const [hasSearched, setHasSearched] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!farmId) return;

    const fetchRecs = async () => {
      setIsLoading(true);
      setError(null);
      setHasSearched(false);
      setRecs([]);
      setExcludes([]);

      if (!localStorage.getItem("access_token")) {
        setError("Please log in to continue.");
        setIsLoading(false);
        return;
      }

      try {
        const response = await apiFetchUrl(`/recommendations/${farmId}`, {
          method: "GET",
          headers: {
            Accept: "application/json",
          },
        });

        if (!response.ok) {
          const errorData = await response.json();

          throw new Error(
            errorData.detail || "Failed to fetch recommendations"
          );
        }

        const data = await response.json();

        setRecs(data.recommendations || []);
        setExcludes(data.excluded_species || []);
        setHasSearched(true);
      } catch (err: unknown) {
        if (err instanceof Error) {
          setError(err.message);
        } else {
          setError("An unexpected error occurred");
        }
      } finally {
        setIsLoading(false);
      }
    };

    fetchRecs();
  }, [farmId]);

  // Triggers the PDF or DOCX download from the reporting service.
  const downloadReport = async (format: "pdf" | "docx") => {
    if (!farmId) return;

    if (!localStorage.getItem("access_token")) {
      setError("Please log in to continue.");
      return;
    }

    try {
      const response = await apiFetchUrl(
        `/reports/farm/${farmId}/export/${format}`,
        {
          method: "GET",
        }
      );

      if (!response.ok) {
        throw new Error(`Failed to generate ${format.toUpperCase()}`);
      }

      const blob = await response.blob();
      const url = window.URL.createObjectURL(blob);

      const a = document.createElement("a");
      a.href = url;
      a.download = `farm_${farmId}_report.${format}`;

      document.body.appendChild(a);
      a.click();

      window.URL.revokeObjectURL(url);
      a.remove();
    } catch {
      setError(`Error downloading ${format.toUpperCase()} report.`);
    }
  };

  const downloadPdf = () => downloadReport("pdf");
  const downloadDocx = () => downloadReport("docx");

  return {
    recs,
    excludes,
    isLoading,
    hasSearched,
    error,
    downloadPdf,
    downloadDocx,
  };
}
