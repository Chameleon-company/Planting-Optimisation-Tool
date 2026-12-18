import type { SpeciesMixSuccess, SpeciesMixNoMix } from "@/hooks/useSpeciesMix";

export const mockSpeciesMix: SpeciesMixSuccess = {
  status: "success",
  farm_id: 101,
  message: null,
  basis: "planned_trees",
  trees_to_split: 1000,
  spare_percent: 10,
  seedlings_to_collect: 1100,
  settings: { top_fit_threshold: 0.8, min_trees_per_species: 10 },
  mixes: [
    {
      mix: "balanced",
      label: "Mix 1: Balanced",
      total: 1000,
      species: [
        { species_id: 1, species_name: "Species 1", score: 0.97, trees: 200 },
        { species_id: 2, species_name: "Species 2", score: 0.94, trees: 150 },
        { species_id: 3, species_name: "Species 3", score: 0.93, trees: 150 },
        { species_id: 4, species_name: "Species 4", score: 0.9, trees: 150 },
        { species_id: 5, species_name: "Species 5", score: 0.88, trees: 150 },
        { species_id: 6, species_name: "Species 6", score: 0.85, trees: 100 },
        { species_id: 7, species_name: "Species 7", score: 0.82, trees: 100 },
      ],
    },
    {
      mix: "more_species",
      label: "Mix 2: More species",
      total: 1000,
      species: [
        { species_id: 1, species_name: "Species 1", score: 0.97, trees: 143 },
        { species_id: 2, species_name: "Species 2", score: 0.94, trees: 143 },
        { species_id: 3, species_name: "Species 3", score: 0.93, trees: 143 },
        { species_id: 4, species_name: "Species 4", score: 0.9, trees: 143 },
        { species_id: 5, species_name: "Species 5", score: 0.88, trees: 143 },
        { species_id: 6, species_name: "Species 6", score: 0.85, trees: 143 },
        { species_id: 7, species_name: "Species 7", score: 0.82, trees: 142 },
      ],
    },
    {
      mix: "best_match",
      label: "Mix 3: Best match only",
      total: 1000,
      species: [
        { species_id: 1, species_name: "Species 1", score: 0.97, trees: 350 },
        { species_id: 2, species_name: "Species 2", score: 0.94, trees: 250 },
        { species_id: 3, species_name: "Species 3", score: 0.93, trees: 200 },
        { species_id: 4, species_name: "Species 4", score: 0.9, trees: 200 },
      ],
    },
  ],
  plant_with_care: [
    {
      species_id: 12,
      species_name: "Species 12",
      reason: "Programme limit at VPA level",
    },
  ],
};

export const mockNoMix: SpeciesMixNoMix = {
  status: "no_mix",
  farm_id: 104,
  reason: "no_capacity",
  message:
    "This farm has no space for additional trees at the current spacing.",
  mixes: [],
  plant_with_care: [],
};

export const mockNoVpaLinked: SpeciesMixNoMix = {
  status: "no_mix",
  farm_id: 105,
  reason: "no_vpa_linked",
  message: "No VPA linked – link this farm to a VPA to see the planting plan.",
  additional_capacity: 1500,
  suitable_species: [
    {
      species_id: 1,
      species_name: "Species 1",
      score: 0.97,
    },
    {
      species_id: 2,
      species_name: "Species 2",
      score: 0.94,
    },
  ],
  mixes: [],
  plant_with_care: [],
};
