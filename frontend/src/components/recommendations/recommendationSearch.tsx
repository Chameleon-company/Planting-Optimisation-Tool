import { useState } from "react";
import "@/pages/recommendations.css";

interface RecommendationSearchProps {
  onSearch: (farmId: string) => void;
  isLoading: boolean;
}

export default function RecommendationSearch({
  onSearch,
  isLoading,
}: RecommendationSearchProps) {
  const [searchInput, setSearchInput] = useState("");

  const handleSearch = () => {
    if (!searchInput.trim()) return;
    onSearch(searchInput);
  };

  return (
    <div className="rec-controls">
      <div className="rec-input-group">
        <label className="rec-label">Farm ID</label>
        <input
          type="text"
          inputMode="numeric"
          pattern="[0-9]*"
          className="rec-input"
          value={searchInput}
          placeholder="e.g. 1"
          onChange={e => {
            const value = e.target.value;
            if (/^\d*$/.test(value)) {
              setSearchInput(value);
            }
          }}
          onKeyDown={e => e.key === "Enter" && handleSearch()}
        />
      </div>
      <button
        className="btn-primary rec-generate-btn"
        onClick={handleSearch}
        disabled={isLoading || !searchInput.trim()}
      >
        {isLoading ? "Analyzing Suitability..." : "Generate Recommendations"}
      </button>
    </div>
  );
}
