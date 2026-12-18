import { useEffect, useState } from "react";
import toast from "react-hot-toast";
import { Helmet } from "react-helmet-async";
import { useRecommendations } from "@/hooks/useRecommendations";
import "./recommendations.css";
import RecommendationHeader from "@/components/recommendations/recommendationHeader";
import RecommendationSearch from "@/components/recommendations/recommendationSearch";
import RecommendationTable from "@/components/recommendations/recommendationTable";
import ExcludedTable from "@/components/recommendations/excludedTable";
import RecommendationDownload from "@/components/recommendations/recommendationDownload";
import RecommendationSkeleton from "@/components/recommendations/recommendationSkeleton";
import SpeciesPlantingPlan from "@/components/recommendations/speciesPlantingPlan";
import { mockSpeciesMix } from "@/components/recommendations/speciesMixMock";
import RecommendationTabs, {
  type RecommendationView,
} from "@/components/recommendations/recommendationTabs";
import { useSpeciesMix } from "@/hooks/useSpeciesMix";

export default function RecommendationPage() {
  const [farmId, setFarmId] = useState("");
  const [activeTab, setActiveTab] =
    useState<RecommendationView>("planting-plan");
  const {
    recs,
    excludes,
    isLoading,
    hasSearched,
    error,
    downloadPdf,
    downloadDocx,
  } = useRecommendations(farmId);

  const {
    data: speciesMixData,
    isLoading: isSpeciesMixLoading,
    error: speciesMixError,
  } = useSpeciesMix("");

  useEffect(() => {
    if (error) {
      toast.error(error);
    }
  }, [error]);

  const topFits = recs.filter(r => r.score_mcda >= 0.8);
  const cautionaryFits = recs.filter(r => r.score_mcda < 0.8);

  return (
    <div className="rec-view-container">
      <Helmet>
        <title>Agroforestry Recommendation | Planting Optimisation Tool</title>
      </Helmet>

      <RecommendationHeader />

      {/* Main Control Container */}
      <div className="rec-controls-wrapper">
        <RecommendationSearch onSearch={setFarmId} isLoading={isLoading} />

        {/* The button only exists in the DOM once hasSearched is true.*/}
        {hasSearched && !isLoading && recs.length > 0 && (
          <RecommendationDownload
            onDownloadPdf={downloadPdf}
            onDownloadDocx={downloadDocx}
          />
        )}
      </div>

      {import.meta.env.DEV && hasSearched && !isLoading && (
        <div className="rec-planting-plan-wrapper">
          <RecommendationTabs activeTab={activeTab} onSelect={setActiveTab} />
        </div>
      )}

      {import.meta.env.DEV &&
        hasSearched &&
        !isLoading &&
        activeTab === "planting-plan" && (
          <div className="rec-planting-plan-wrapper">
            {isSpeciesMixLoading ? (
              <RecommendationSkeleton />
            ) : speciesMixError ? (
              <div className="rec-error-message">
                <p>
                  <strong>Error:</strong> {speciesMixError}
                </p>
              </div>
            ) : (
              <SpeciesPlantingPlan data={speciesMixData ?? mockSpeciesMix} />
            )}
          </div>
        )}

      {/* Localized Error Message */}
      {error && (
        <div className="rec-error-message">
          <p>
            <strong>Error:</strong> {error}
          </p>
        </div>
      )}

      {isLoading && <RecommendationSkeleton />}

      {hasSearched &&
        !isLoading &&
        (!import.meta.env.DEV || activeTab === "species-recommendations") && (
          <div className="rec-results-layout">
            <RecommendationTable
              title="Top Fit Species"
              data={topFits}
              emptyMessage="No highly suitable species found."
              type="top"
            />
            <RecommendationTable
              title="Cautionary Species"
              data={cautionaryFits}
              emptyMessage="No species with moderate suitability found."
              type="caut"
            />
            <ExcludedTable data={excludes} />
          </div>
        )}
    </div>
  );
}
