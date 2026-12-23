import { Sprout, TriangleAlert } from "lucide-react";
import type { PlantWithCare } from "@/hooks/useSpeciesMix";

interface PlantingWithCareProps {
  species: PlantWithCare[];
}

export default function PlantingWithCare({ species }: PlantingWithCareProps) {
  if (species.length === 0) {
    return null;
  }

  return (
    <section className="planting-care">
      <div className="planting-care-header">
        <h2>Plant with care</h2>
        <TriangleAlert size={24} aria-hidden="true" />
      </div>

      <p>
        These species require additional care and are not included in the
        planting mixes.
      </p>

      <div className="planting-care-list">
        {species.map(item => (
          <div key={item.species_id} className="planting-care-item">
            <div className="planting-care-name">
              <Sprout size={20} aria-hidden="true" />
              <strong>{item.species_name}</strong>
            </div>

            <div className="planting-care-reason">
              <strong>Reason: </strong>
              {item.reason}
            </div>
          </div>
        ))}
      </div>
    </section>
  );
}
