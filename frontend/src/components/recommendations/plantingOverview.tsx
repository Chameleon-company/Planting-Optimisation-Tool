import { Info, Sprout } from "lucide-react";
import type { SpeciesMixSuccess } from "@/hooks/useSpeciesMix";

interface PlantingOverviewProps {
  data: SpeciesMixSuccess;
}

export default function PlantingOverview({ data }: PlantingOverviewProps) {
  const plannedShare =
    data.seedlings_to_collect > 0
      ? (data.trees_to_split / data.seedlings_to_collect) * 100
      : 0;

  const spareShare = data.seedlings_to_collect > 0 ? 100 - plannedShare : 0;

  const isPlannedTrees = data.basis === "planned_trees";

  return (
    <section className="planting-overview">
      <div className="planting-overview-header">
        <h2>Planting overview</h2>
        <Sprout size={28} />
      </div>

      <div className="planting-overview-stats">
        <div className="planting-stat">
          <span>Trees to plant</span>
          <strong>{data.trees_to_split.toLocaleString()}</strong>
          <small>
            {isPlannedTrees ? "Planned trees" : "Additional capacity"}
          </small>
        </div>

        <div className="planting-stat planting-stat-highlight">
          <span>Seedlings to collect</span>
          <strong>{data.seedlings_to_collect.toLocaleString()}</strong>
          <small>Includes {data.spare_percent}% spare</small>
        </div>
      </div>

      <div className="seedling-allocation">
        <div className="seedling-allocation-header">
          <span>Seedling allocation</span>
          <span>+{data.spare_percent}%</span>
        </div>

        <div className="seedling-allocation-bar" aria-hidden="true">
          <div
            className="seedling-planned-bar"
            style={{ width: `${plannedShare}%` }}
          />
          <div
            className="seedling-spare-bar"
            style={{ width: `${spareShare}%` }}
          />
        </div>

        <div className="seedling-allocation-legend">
          <span>
            <i className="seedling-planned-dot" />
            Trees to plant
          </span>

          <span>
            <i className="seedling-spare-dot" />
            Spare seedlings
          </span>
        </div>
      </div>

      <div className="planting-overview-basis">
        <Info size={16} />
        <span>
          {isPlannedTrees
            ? "Based on the farmer's planned trees."
            : "Based on the farm's additional planting capacity."}
        </span>
      </div>
    </section>
  );
}
