import type { SpeciesMix } from "@/hooks/useSpeciesMix";

interface PlantingSpeciesDistributionProps {
  mix: SpeciesMix;
}

const speciesColors = [
  "#3b5845",
  "#73966d",
  "#a8c99b",
  "#c4ddaa",
  "#d9f46c",
  "#c6a56d",
  "#789a99",
];

export default function PlantingSpeciesDistribution({
  mix,
}: PlantingSpeciesDistributionProps) {
  let cumulativeTrees = 0;

  const species = mix.species.map((item, index) => {
    const percentage = mix.total > 0 ? (item.trees / mix.total) * 100 : 0;

    cumulativeTrees += item.trees;

    return {
      ...item,
      percentage,
      color: speciesColors[index % speciesColors.length],
      cumulativeTrees,
    };
  });

  const dots = Array.from({ length: 100 }, (_, index) => {
    const position = ((index + 0.5) / 100) * mix.total;

    return species.find(item => position < item.cumulativeTrees)?.color;
  });

  return (
    <section className="planting-distribution">
      <h2>Species distribution</h2>

      <p>Tree allocation by species for the selected planting mix.</p>

      <div className="planting-distribution-layout">
        <div className="planting-dot-panel">
          <h3>Planting composition</h3>

          <div className="planting-dot-grid" aria-hidden="true">
            {dots.map((color, index) => (
              <span
                key={index}
                className="planting-dot"
                style={{ backgroundColor: color ?? "#dce4d9" }}
              />
            ))}
          </div>

          <small>
            Each dot represents approximately 1% of the total trees.
          </small>
        </div>

        <div className="planting-species-list">
          {species.map(item => (
            <div key={item.species_id} className="planting-species-item">
              <div className="planting-species-header">
                <div className="planting-species-name">
                  <span
                    className="planting-species-color"
                    style={{ backgroundColor: item.color }}
                  />

                  <strong>{item.species_name}</strong>
                </div>

                <strong>{item.trees.toLocaleString()} trees</strong>
              </div>

              <div className="planting-species-details">
                <span>Suitability: {(item.score * 100).toFixed(0)}%</span>

                <span>{item.percentage.toFixed(1)}%</span>
              </div>

              <div className="planting-species-track">
                <div
                  className="planting-species-fill"
                  style={{
                    backgroundColor: item.color,
                    width: `${item.percentage}%`,
                  }}
                />
              </div>
            </div>
          ))}

          <div className="planting-species-total">
            <strong>Total trees</strong>
            <strong>{mix.total.toLocaleString()}</strong>
          </div>
        </div>
      </div>
    </section>
  );
}
