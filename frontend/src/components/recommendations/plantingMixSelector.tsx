import { CheckCircle2, Circle } from "lucide-react";
import type { SpeciesMix } from "@/hooks/useSpeciesMix";

interface PlantingMixSelectorProps {
  mixes: SpeciesMix[];
  selectedMix: string;
  onSelect: (mix: string) => void;
}

export default function PlantingMixSelector({
  mixes,
  selectedMix,
  onSelect,
}: PlantingMixSelectorProps) {
  return (
    <section className="planting-mix-selector">
      <h2>Planting strategy</h2>

      <p>Select a species mix for your planting plan.</p>

      <div className="planting-mix-grid">
        {mixes.map(mix => {
          const isSelected = selectedMix === mix.mix;

          return (
            <button
              key={mix.mix}
              type="button"
              className={`planting-mix-card ${
                isSelected ? "planting-mix-selected" : ""
              }`}
              onClick={() => onSelect(mix.mix)}
              aria-pressed={isSelected}
            >
              <div className="planting-mix-card-header">
                <span>{mix.label}</span>

                {isSelected ? <CheckCircle2 size={20} /> : <Circle size={20} />}
              </div>

              <small>
                {mix.species.length}{" "}
                {mix.species.length === 1 ? "species" : "species"}
              </small>
            </button>
          );
        })}
      </div>
    </section>
  );
}
