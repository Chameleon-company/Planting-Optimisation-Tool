import { Sprout, ListTree } from "lucide-react";

export type RecommendationView = "planting-plan" | "species-recommendations";

interface RecommendationTabsProps {
  activeTab: RecommendationView;
  onSelect: (tab: RecommendationView) => void;
}

export default function RecommendationTabs({
  activeTab,
  onSelect,
}: RecommendationTabsProps) {
  return (
    <div
      className="rec-view-tabs"
      role="group"
      aria-label="Recommendation view"
    >
      <button
        type="button"
        className={`rec-view-tab ${
          activeTab === "planting-plan" ? "rec-view-tab-active" : ""
        }`}
        aria-pressed={activeTab === "planting-plan"}
        onClick={() => onSelect("planting-plan")}
      >
        <Sprout size={20} aria-hidden="true" />
        <span>Planting Plan</span>
      </button>

      <button
        type="button"
        className={`rec-view-tab ${
          activeTab === "species-recommendations" ? "rec-view-tab-active" : ""
        }`}
        aria-pressed={activeTab === "species-recommendations"}
        onClick={() => onSelect("species-recommendations")}
      >
        <ListTree size={20} aria-hidden="true" />
        <span>Species Recommendations</span>
      </button>
    </div>
  );
}
