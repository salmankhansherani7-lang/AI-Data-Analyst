import React from "react";
import { BarChart3, CheckCircle2, FileDown, ShieldCheck, Sparkles, UploadCloud } from "lucide-react";

export const HelpPage: React.FC<{ darkMode: boolean }> = ({ darkMode }) => {
  const cardCls = darkMode
    ? "border-slate-800 bg-slate-900 text-slate-100"
    : "border-[#E8EDF4] bg-white text-[#17243A] shadow-[0_2px_12px_rgba(23,36,58,0.04)]";

  return (
    <div className="mx-auto max-w-5xl space-y-5">
      <div className={`rounded-2xl border p-6 ${cardCls}`}>
        <h2 className="text-xl font-bold">Help & Documentation</h2>
        <p className="mt-1 text-xs text-[#8290A5]">
          AI Data Analyst combines deterministic Python/Pandas calculations with Google Gemini AI explanations and ReportLab PDF exports.
        </p>

        <div className="mt-5 grid grid-cols-1 gap-4 md:grid-cols-3">
          {[
            {
              icon: UploadCloud,
              title: "1. Upload Your Files",
              desc: "Drop CSV, XLSX, XLS, JSON, TSV, Parquet, XML, PDF (with OCR fallback), DOCX, or TXT files in Overview or Data Management.",
              color: "text-[#3765E8] bg-[#EEF3FD]",
            },
            {
              icon: BarChart3,
              title: "2. Explore & Visualize",
              desc: "Inspect automatic KPIs, descriptive stats, PCA clusters, outliers, and build 12 interactive chart types via controls or AI prompts.",
              color: "text-[#7955D9] bg-[#F3EFFC]",
            },
            {
              icon: FileDown,
              title: "3. Ask AI & Export PDF",
              desc: "Chat in plain English with verified Pandas evidence, then export charts (PNG, SVG, PDF) or full multi-page PDF executive reports.",
              color: "text-[#21A67A] bg-[#E9F7F2]",
            },
          ].map((c) => {
            const Icon = c.icon;
            return (
              <div key={c.title} className="rounded-xl border border-[#E8EDF4] bg-[#F6F8FC] p-4 text-[#17243A]">
                <div className={`mb-3 inline-flex h-10 w-10 items-center justify-center rounded-xl ${c.color}`}>
                  <Icon className="h-5 w-5" />
                </div>
                <h4 className="text-sm font-bold">{c.title}</h4>
                <p className="mt-1 text-xs leading-relaxed text-[#8290A5]">{c.desc}</p>
              </div>
            );
          })}
        </div>
      </div>

      <div className="grid grid-cols-1 gap-5 md:grid-cols-2">
        <div className={`rounded-2xl border p-5 ${cardCls}`}>
          <h3 className="flex items-center gap-2 text-sm font-bold">
            <Sparkles className="h-4 w-4 text-[#7955D9]" />
            Verified AI Architecture
          </h3>
          <ul className="mt-3 space-y-2 text-xs text-[#8290A5]">
            <li className="flex items-start gap-2">
              <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#21A67A]" />
              <span>User questions trigger deterministic Pandas calculations (sums, averages, rankings, correlations, outliers) first.</span>
            </li>
            <li className="flex items-start gap-2">
              <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#21A67A]" />
              <span>Gemini receives verified numbers and bounded redacted samples — never arbitrary code execution.</span>
            </li>
            <li className="flex items-start gap-2">
              <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#21A67A]" />
              <span>If Gemini is offline or unconfigured, a Pandas local analytical fallback answers supported calculations automatically.</span>
            </li>
          </ul>
        </div>

        <div className={`rounded-2xl border p-5 ${cardCls}`}>
          <h3 className="flex items-center gap-2 text-sm font-bold">
            <ShieldCheck className="h-4 w-4 text-[#21A67A]" />
            Supported File Formats (Up to 50 MB)
          </h3>
          <div className="mt-3 grid grid-cols-2 gap-2 text-xs">
            <div>
              <p className="font-semibold">Structured Datasets</p>
              <p className="mt-1 text-[#8290A5]">CSV, XLSX, XLS, JSON, TSV, Parquet, XML</p>
            </div>
            <div>
              <p className="font-semibold">Documents</p>
              <p className="mt-1 text-[#8290A5]">PDF (text + tables + scanned OCR), DOCX, TXT</p>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};

