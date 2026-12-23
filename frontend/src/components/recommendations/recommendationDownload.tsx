import { useState } from "react";
import { Download, ChevronDown, FileText } from "lucide-react";

interface RecommendationDownloadProps {
  onDownloadPdf: () => Promise<void>;
  onDownloadDocx: () => Promise<void>;
}

export default function RecommendationDownload({
  onDownloadPdf,
  onDownloadDocx,
}: RecommendationDownloadProps) {
  const [isOpen, setIsOpen] = useState(false);

  return (
    <div className="rec-download-container">
      <button
        type="button"
        className="rec-download-report-btn"
        aria-expanded={isOpen}
        onClick={() => setIsOpen(!isOpen)}
      >
        <Download size={20} />
        Download Report
        <ChevronDown size={16} />
      </button>

      {isOpen && (
        <div className="rec-download-menu">
          <button
            type="button"
            onClick={() => {
              setIsOpen(false);
              void onDownloadPdf();
            }}
          >
            <FileText size={18} />
            Download PDF
          </button>

          <button
            type="button"
            onClick={() => {
              setIsOpen(false);
              void onDownloadDocx();
            }}
          >
            <FileText size={18} />
            Download DOCX
          </button>
        </div>
      )}
    </div>
  );
}
