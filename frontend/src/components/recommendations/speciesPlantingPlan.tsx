import { useState } from "react";
import type { SpeciesMixResponse } from "@/hooks/useSpeciesMix";
import PlantingOverview from "./plantingOverview";
import PlantingMixSelector from "./plantingMixSelector";
import PlantingSpeciesDistribution from "./plantingSpeciesDistribution";
import "./speciesPlantingPlan.css";
import PlantingWithCare from "./plantingWithCare";
import { Info } from "lucide-react";
import PlantingNoVpa from "./plantingNoVpa";

interface SpeciesPlantingPlanProps {
  data: SpeciesMixResponse;
}

export default function SpeciesPlantingPlan({
  data,
}: SpeciesPlantingPlanProps) {
  const [selectedMix, setSelectedMix] = useState("balanced");

  if (data.status === "no_mix" && data.reason === "no_vpa_linked") {
    return <PlantingNoVpa data={data} />;
  }

  if (data.status === "no_mix") {
    return (
      <div className="species-plan-empty">
        <h3>No planting mix available</h3>
        <p>{data.message}</p>
      </div>
    );
  }

  const activeMix =
    data.mixes.find(mix => mix.mix === selectedMix) ?? data.mixes[0];

  return (
    <div className="species-plan-container">
      <PlantingOverview data={data} />

      <PlantingMixSelector
        mixes={data.mixes}
        selectedMix={selectedMix}
        onSelect={setSelectedMix}
      />

      {activeMix && <PlantingSpeciesDistribution mix={activeMix} />}

      <PlantingWithCare species={data.plant_with_care} />

      <div className="planting-spacing-note">
        <Info size={20} aria-hidden="true" />

        <div>
          <strong>Planting assumption</strong>
          <p>These numbers assume block planting at 3 x 3 m spacing.</p>
        </div>
      </div>
    </div>
  );
}
