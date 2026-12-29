import { useEffect, useState } from "react";
import { apiFetchUrl } from "../utils/apiFetch";

export interface MixSpecies {
  species_id: number;
  species_name: string;
  species_common_name?: string;
  score: number;
  trees: number;
}

export interface SpeciesMix {
  mix: "balanced" | "more_species" | "best_match";
  label: string;
  total: number;
  species: MixSpecies[];
}

export interface PlantWithCare {
  species_id: number;
  species_name: string;
  reason: string;
}

export interface SpeciesMixSettings {
  top_fit_threshold: number;
  min_trees_per_species: number;
}

export interface SpeciesMixSuccess {
  status: "success";
  farm_id: number;
  message: string | null;
  basis: "planned_trees" | "additional_capacity";
  trees_to_split: number;
  spare_percent: number;
  seedlings_to_collect: number;
  settings: SpeciesMixSettings;
  mixes: SpeciesMix[];
  plant_with_care: PlantWithCare[];
}

export interface SpeciesMixNoMix {
  status: "no_mix";
  farm_id: number;
  reason:
    | "no_capacity"
    | "no_top_fit_species"
    | "no_vpa_linked"
    | "no_vpa_species"
    | "missing_terrain_data";
  message: string;
  additional_capacity?: number;
  suitable_species?: {
    species_id: number;
    species_name: string;
    species_common_name?: string | null;
    score: number;
  }[];
  mixes: [];
  plant_with_care: PlantWithCare[];
}

export type SpeciesMixResponse = SpeciesMixSuccess | SpeciesMixNoMix;

export function useSpeciesMix(farmId: string) {
  const [data, setData] = useState<SpeciesMixResponse | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setData(null);
    setError(null);

    if (!farmId) {
      setIsLoading(false);
      return;
    }

    const controller = new AbortController();

    const fetchSpeciesMix = async () => {
      setIsLoading(true);

      try {
        const response = await apiFetchUrl(
          `/sapling_estimation/${farmId}/species-mix`,
          {
            method: "GET",
            headers: {
              Accept: "application/json",
            },
            signal: controller.signal,
          }
        );

        if (!response.ok) {
          throw new Error("Failed to fetch planting plan.");
        }

        const result: SpeciesMixResponse = await response.json();

        if (!controller.signal.aborted) {
          setData(result);
        }
      } catch (err: unknown) {
        if (!controller.signal.aborted) {
          setError(
            err instanceof Error ? err.message : "An unexpected error occurred."
          );
        }
      } finally {
        if (!controller.signal.aborted) {
          setIsLoading(false);
        }
      }
    };

    void fetchSpeciesMix();

    return () => controller.abort();
  }, [farmId]);

  return { data, isLoading, error };
}
