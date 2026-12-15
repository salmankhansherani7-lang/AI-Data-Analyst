import React, { useEffect, useState } from "react";
import { AlertTriangle, CheckCircle2, Info, Loader2, RefreshCw, Sparkles } from "lucide-react";
import { getAiInsights } from "../api/client";
import type { OverviewResponse } from "../types";

interface AiInsightsPageProps {
  datasetId: string | null;
  overview: OverviewResponse | null;
  darkMode: boolean;
}

export const AiInsightsPage: React.FC<AiInsightsPageProps> = ({ datasetId, overview, darkMode }) => {
  const [data, setData] = useState<{
    statistical_findings: any[];
    ai_interpretation: {
      answer: string;
      used_gemini: boolean;
      model_used: string;
      error_message?: string;
      redacted_columns?: string[];
    };
  } | null>(null);
  const [loading, setLoading] = useState(false);

  const load = async () => {
    if (!datasetId) return;
    setLoading(true);
    try {
      const res = await getAiInsights(datasetId);
      setData(res);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [datasetId, overview?.dataset.use_cleaned]);

  if (!datasetId || !overview) {
    return (
      <div className="rounded-2xl border border-[#E8EDF4] bg-white p-8 text-center text-sm text-[#8290A5]">
        Upload a dataset to generate verified statistical findings and AI business insights.
      </div>
    );
  }

  const cardCls = darkMode
    ? "border-slate-800 bg-slate-900 text-slate-100"
    : "border-[#E8EDF4] bg-white text-[#17243A] shadow-[0_2px_12px_rgba(23,36,58,0.04)]";

  return (
    <div className="space-y-5">
      {/* Section A: Verified Statistical Findings */}
      <div className={`rounded-2xl border p-5 ${cardCls}`}>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <span className="rounded-md bg-[#E9F7F2] px-2.5 py-0.5 text-[11px] font-bold text-[#21A67A]">
              SECTION A • DETERMINISTIC PANDAS MATH
            </span>
            <h3 className="mt-1.5 text-base font-bold">Verified Statistical Findings</h3>
            <p className="text-xs text-[#8290A5]">
              Computed directly via Pandas & NumPy — zero AI guessing.
            </p>
          </div>
          <button
            onClick={load}
            disabled={loading}
            className="inline-flex items-center gap-1.5 rounded-xl border border-[#E8EDF4] px-3.5 py-2 text-xs font-semibold hover:bg-[#F6F8FC]"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
            Refresh Insights
          </button>
        </div>

        <div className="mt-4 grid grid-cols-1 gap-3 md:grid-cols-2">
          {(data?.statistical_findings || overview.findings).map((f: any, idx: number) => (
            <div
              key={idx}
              className={`flex items-start gap-3 rounded-xl border p-3.5 text-xs ${
                f.severity === "Warning"
                  ? "border-amber-200 bg-amber-50/70 text-amber-950"
                  : f.severity === "Good"
                  ? "border-[#21A67A]/25 bg-[#E9F7F2]/70 text-[#17243A]"
                  : "border-[#E8EDF4] bg-[#F6F8FC] text-[#17243A]"
              }`}
            >
              {f.severity === "Warning" ? (
                <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" />
              ) : f.severity === "Good" ? (
                <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-[#21A67A]" />
              ) : (
                <Info className="mt-0.5 h-4 w-4 shrink-0 text-[#3765E8]" />
              )}
              <div>
                <div className="text-[10.5px] font-bold uppercase tracking-wide text-[#8290A5]">
                  {f.category}
                </div>
                <div className="font-semibold">{f.title}</div>
                <div className="mt-0.5 text-[11.5px] text-[#475569]">{f.evidence}</div>
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* Section B: AI Business Interpretations */}
      <div className={`rounded-2xl border p-5 ${cardCls}`}>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <span className="rounded-md bg-[#F3EFFC] px-2.5 py-0.5 text-[11px] font-bold text-[#7955D9]">
              SECTION B • AI BUSINESS INTERPRETATION
            </span>
            <h3 className="mt-1.5 flex items-center gap-2 text-base font-bold">
              <Sparkles className="h-4 w-4 text-[#7955D9]" />
              AI Insights, Risks & Recommendations
            </h3>
          </div>
          {data?.ai_interpretation && (
            <span className="rounded-lg bg-[#EEF3FD] px-2.5 py-1 text-[11px] font-semibold text-[#3765E8]">
              Engine: {data.ai_interpretation.model_used}
            </span>
          )}
        </div>

        {loading && !data ? (
          <div className="flex items-center gap-2 py-8 text-xs text-[#8290A5]">
            <Loader2 className="h-4 w-4 animate-spin text-[#3765E8]" />
            <span>Generating executive interpretation...</span>
          </div>
        ) : data?.ai_interpretation ? (
          <div className="mt-4 space-y-3">
            {data.ai_interpretation.error_message && (
              <div className="rounded-xl border border-amber-200 bg-amber-50 px-3.5 py-2 text-xs text-amber-900">
                {data.ai_interpretation.error_message}
              </div>
            )}
            <div className="whitespace-pre-wrap rounded-xl border border-[#E8EDF4] bg-[#F6F8FC] p-4 text-xs leading-relaxed text-[#17243A]">
              {data.ai_interpretation.answer}
            </div>
          </div>
        ) : null}
      </div>
    </div>
  );
};

