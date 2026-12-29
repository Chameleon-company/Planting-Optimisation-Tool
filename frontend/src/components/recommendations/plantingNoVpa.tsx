import { AlertTriangle, Sprout } from "lucide-react";
import type { SpeciesMixNoMix } from "@/hooks/useSpeciesMix";

interface PlantingNoVpaProps {
  data: SpeciesMixNoMix;
}

export default function PlantingNoVpa({ data }: PlantingNoVpaProps) {
  return (
    <section className="planting-no-vpa">
      <div className="planting-no-vpa-header">
        <h2>Planting overview</h2>
        <Sprout size={28} />
      </div>

      {data.additional_capacity !== undefined && (
        <div className="planting-no-vpa-capacity">
          <span>Additional planting capacity</span>
          <strong>{data.additional_capacity.toLocaleString()}</strong>
          <small>Trees</small>
        </div>
      )}

      <div className="planting-no-vpa-notice">
        <AlertTriangle size={22} />
        <p>{data.message}</p>
      </div>

      <div className="planting-no-vpa-species">
        <h2>Suitable species</h2>

        {data.suitable_species?.map(species => (
          <div key={species.species_id} className="planting-no-vpa-species-row">
            <span>{species.species_name}</span>

            <div className="planting-no-vpa-score-bar">
              <div
                className="planting-no-vpa-score-fill"
                style={{ width: `${species.score * 100}%` }}
              />
            </div>

            <strong>{(species.score * 100).toFixed(1)}%</strong>
          </div>
        ))}
      </div>
    </section>
  );
}
