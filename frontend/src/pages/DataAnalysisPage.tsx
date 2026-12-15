import React, { useEffect, useState } from "react";
import { AlertTriangle, CheckCircle2, Layers, ShieldAlert } from "lucide-react";
import {
  getDatasetAnalysis,
  runBivariate,
  runMultivariate,
  runUnivariate,
} from "../api/client";
import type { OverviewResponse } from "../types";

interface DataAnalysisPageProps {
  datasetId: string | null;
  overview: OverviewResponse | null;
  darkMode: boolean;
}

export const DataAnalysisPage: React.FC<DataAnalysisPageProps> = ({ datasetId, overview, darkMode }) => {
  const [tab, setTab] = useState<"descriptive" | "univariate" | "bivariate" | "multivariate" | "quality">("descriptive");
  const [corrMethod, setCorrMethod] = useState<"pearson" | "spearman">("pearson");
  const [analysis, setAnalysis] = useState<Record<string, any> | null>(null);

  const [uniCol, setUniCol] = useState<string>("");
  const [uniResult, setUniResult] = useState<Record<string, any> | null>(null);

  const [biX, setBiX] = useState<string>("");
  const [biY, setBiY] = useState<string>("");
  const [biResult, setBiResult] = useState<Record<string, any> | null>(null);

  const [multiResult, setMultiResult] = useState<Record<string, any> | null>(null);

  useEffect(() => {
    if (!datasetId || !overview) return;
    getDatasetAnalysis(datasetId, corrMethod).then(setAnalysis).catch(() => setAnalysis(null));
    const cols = overview.columns;
    if (cols.length) {
      setUniCol(cols[0]);
      setBiX(cols[0]);
      setBiY(cols[1] || cols[0]);
    }
  }, [datasetId, corrMethod, overview?.dataset.id, overview?.dataset.use_cleaned]);

  useEffect(() => {
    if (datasetId && uniCol && tab === "univariate") {
      runUnivariate(datasetId, uniCol).then(setUniResult).catch(() => setUniResult(null));
    }
  }, [datasetId, uniCol, tab]);

  useEffect(() => {
    if (datasetId && biX && biY && tab === "bivariate") {
      runBivariate(datasetId, biX, biY).then(setBiResult).catch(() => setBiResult(null));
    }
  }, [datasetId, biX, biY, tab]);

  useEffect(() => {
    if (datasetId && tab === "multivariate") {
      runMultivariate(datasetId, []).then(setMultiResult).catch(() => setMultiResult(null));
    }
  }, [datasetId, tab]);

  if (!datasetId || !overview) {
    return (
      <div className="rounded-2xl border border-[#E8EDF4] bg-white p-8 text-center text-sm text-[#8290A5]">
        Upload a dataset from Overview or Data Management to run statistical analysis.
      </div>
    );
  }

  const cardCls = darkMode
    ? "border-slate-800 bg-slate-900 text-slate-100"
    : "border-[#E8EDF4] bg-white text-[#17243A] shadow-[0_2px_12px_rgba(23,36,58,0.04)]";

  return (
    <div className="space-y-5">
      {/* Sub-navigation tabs */}
      <div className="flex flex-wrap gap-2">
        {[
          { id: "descriptive", label: "Descriptive & Correlations" },
          { id: "univariate", label: "Univariate Analysis" },
          { id: "bivariate", label: "Bivariate Comparison" },
          { id: "multivariate", label: "Multivariate (PCA & Clustering)" },
          { id: "quality", label: "Outliers & Data Quality Audit" },
        ].map((t) => (
          <button
            key={t.id}
            onClick={() => setTab(t.id as any)}
            className={`rounded-xl px-4 py-2 text-xs font-semibold transition ${
              tab === t.id
                ? "bg-[#3765E8] text-white shadow-sm"
                : darkMode
                ? "border border-slate-800 bg-slate-900 text-slate-300"
                : "border border-[#E8EDF4] bg-white text-[#17243A] hover:bg-[#F6F8FC]"
            }`}
          >
            {t.label}
          </button>
        ))}
      </div>

      {tab === "descriptive" && analysis && (
        <div className="space-y-5">
          <div className={`rounded-2xl border p-5 ${cardCls}`}>
            <h3 className="text-sm font-bold">Numeric Descriptive Statistics</h3>
            {analysis.numeric_summary?.length === 0 ? (
              <p className="mt-2 text-xs text-[#8290A5]">No numeric columns found in this dataset.</p>
            ) : (
              <div className="mt-3 overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead>
                    <tr className="border-b border-[#E8EDF4] bg-[#F6F8FC] text-[#8290A5]">
                      {["Column", "Count", "Sum", "Mean", "Median", "Mode", "Std Dev", "Variance", "Min", "25%", "75%", "Max"].map((h) => (
                        <th key={h} className="whitespace-nowrap px-2.5 py-2 font-semibold">
                          {h}
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {analysis.numeric_summary.map((r: any) => (
                      <tr key={r.Column} className="border-b border-[#F1F5F9]">
                        <td className="px-2.5 py-2 font-semibold">{r.Column}</td>
                        <td className="px-2.5 py-2">{r.Count}</td>
                        <td className="px-2.5 py-2">{r.Sum}</td>
                        <td className="px-2.5 py-2">{r.Mean}</td>
                        <td className="px-2.5 py-2">{r.Median}</td>
                        <td className="px-2.5 py-2">{r.Mode}</td>
                        <td className="px-2.5 py-2">{r["Std Dev"]}</td>
                        <td className="px-2.5 py-2">{r.Variance}</td>
                        <td className="px-2.5 py-2">{r.Min}</td>
                        <td className="px-2.5 py-2">{r["25%"]}</td>
                        <td className="px-2.5 py-2">{r["75%"]}</td>
                        <td className="px-2.5 py-2">{r.Max}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>

          <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
            <div className={`rounded-2xl border p-5 ${cardCls}`}>
              <h3 className="text-sm font-bold">Categorical & Date Frequency Summary</h3>
              {analysis.categorical_summary?.length === 0 ? (
                <p className="mt-2 text-xs text-[#8290A5]">No categorical columns present.</p>
              ) : (
                <div className="mt-3 overflow-x-auto">
                  <table className="w-full text-left text-xs">
                    <thead>
                      <tr className="border-b border-[#E8EDF4] text-[#8290A5]">
                        <th className="py-2 pr-2 font-semibold">Column</th>
                        <th className="py-2 pr-2 font-semibold">Unique</th>
                        <th className="py-2 pr-2 font-semibold">Top Value</th>
                        <th className="py-2 font-semibold">Share</th>
                      </tr>
                    </thead>
                    <tbody>
                      {analysis.categorical_summary.map((c: any) => (
                        <tr key={c.Column} className="border-b border-[#F1F5F9]">
                          <td className="py-2 pr-2 font-semibold">{c.Column}</td>
                          <td className="py-2 pr-2">{c["Unique Values"]}</td>
                          <td className="py-2 pr-2">{c["Top Value"]}</td>
                          <td className="py-2">{c["Top Share (%)"]}%</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>

            <div className={`rounded-2xl border p-5 ${cardCls}`}>
              <div className="flex items-center justify-between">
                <h3 className="text-sm font-bold">Correlation Analysis</h3>
                <select
                  value={corrMethod}
                  onChange={(e) => setCorrMethod(e.target.value as any)}
                  className="rounded-lg border border-[#E8EDF4] bg-white px-2.5 py-1 text-xs"
                >
                  <option value="pearson">Pearson r</option>
                  <option value="spearman">Spearman rho</option>
                </select>
              </div>
              {analysis.strong_correlations?.length > 0 ? (
                <div className="mt-3 space-y-2">
                  {analysis.strong_correlations.map((p: any, idx: number) => (
                    <div key={idx} className="flex items-center justify-between rounded-xl bg-[#F6F8FC] px-3 py-2 text-xs">
                      <span className="font-semibold">
                        {p.column_a} vs {p.column_b}
                      </span>
                      <span className="font-bold text-[#3765E8]">
                        r = {p.correlation} ({p.strength} {p.direction})
                      </span>
                    </div>
                  ))}
                </div>
              ) : (
                <p className="mt-3 text-xs text-[#8290A5]">No strong correlations (|r| &gt;= 0.4) or fewer than 2 numeric columns.</p>
              )}
            </div>
          </div>
        </div>
      )}

      {tab === "univariate" && (
        <div className={`rounded-2xl border p-5 ${cardCls}`}>
          <div className="flex flex-wrap items-center justify-between gap-3">
            <h3 className="text-sm font-bold">Univariate Variable Explorer</h3>
            <select
              value={uniCol}
              onChange={(e) => setUniCol(e.target.value)}
              className="rounded-xl border border-[#E8EDF4] bg-white px-3 py-1.5 text-xs font-medium"
            >
              {overview.columns.map((c) => (
                <option key={c} value={c}>
                  {c}
                </option>
              ))}
            </select>
          </div>
          {uniResult && (
            <div className="mt-4 space-y-4">
              <div className="grid grid-cols-2 gap-3 sm:grid-cols-5">
                {Object.entries(uniResult.stats || {}).map(([k, v]) => (
                  <div key={k} className="rounded-xl border border-[#E8EDF4] bg-[#F6F8FC] p-3">
                    <div className="text-[11px] text-[#8290A5]">{k}</div>
                    <div className="mt-0.5 text-sm font-bold text-[#17243A]">{String(v)}</div>
                  </div>
                ))}
              </div>
              <div className="space-y-1.5">
                {(uniResult.bins || uniResult.frequencies || []).map((item: any, idx: number) => {
                  const maxVal = Math.max(
                    ...(uniResult.bins || uniResult.frequencies || []).map((x: any) => x.count || 1)
                  );
                  const pct = Math.round(((item.count || 0) / maxVal) * 100);
                  return (
                    <div key={idx} className="flex items-center gap-3 text-xs">
                      <span className="w-40 truncate text-[#8290A5]">{item.bin || item.value}</span>
                      <div className="h-2.5 flex-1 overflow-hidden rounded-full bg-[#EEF3FD]">
                        <div className="h-full rounded-full bg-[#3765E8]" style={{ width: `${pct}%` }} />
                      </div>
                      <span className="w-16 text-right font-semibold">{item.count}</span>
                    </div>
                  );
                })}
              </div>
            </div>
          )}
        </div>
      )}

      {tab === "bivariate" && (
        <div className={`rounded-2xl border p-5 ${cardCls}`}>
          <div className="flex flex-wrap items-center gap-3">
            <h3 className="mr-auto text-sm font-bold">Bivariate Variable Comparison</h3>
            <select
              value={biX}
              onChange={(e) => setBiX(e.target.value)}
              className="rounded-xl border border-[#E8EDF4] bg-white px-3 py-1.5 text-xs"
            >
              {overview.columns.map((c) => (
                <option key={c} value={c}>
                  X: {c}
                </option>
              ))}
            </select>
            <select
              value={biY}
              onChange={(e) => setBiY(e.target.value)}
              className="rounded-xl border border-[#E8EDF4] bg-white px-3 py-1.5 text-xs"
            >
              {overview.columns.map((c) => (
                <option key={c} value={c}>
                  Y: {c}
                </option>
              ))}
            </select>
          </div>
          {biResult && (
            <div className="mt-4 space-y-4">
              <div className="grid grid-cols-2 gap-3 sm:grid-cols-5">
                {Object.entries(biResult.summary || {}).map(([k, v]) => (
                  <div key={k} className="rounded-xl border border-[#E8EDF4] bg-[#F6F8FC] p-3">
                    <div className="text-[11px] text-[#8290A5]">{k}</div>
                    <div className="mt-0.5 text-sm font-bold text-[#17243A]">{String(v)}</div>
                  </div>
                ))}
              </div>
              {biResult.rows?.length > 0 && (
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs">
                    <thead>
                      <tr className="border-b border-[#E8EDF4] text-[#8290A5]">
                        {Object.keys(biResult.rows[0]).map((col) => (
                          <th key={col} className="px-3 py-2 font-semibold">
                            {col}
                          </th>
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      {biResult.rows.map((r: any, idx: number) => (
                        <tr key={idx} className="border-b border-[#F1F5F9]">
                          {Object.keys(biResult.rows[0]).map((col) => (
                            <td key={col} className="px-3 py-2">
                              {String(r[col] ?? "")}
                            </td>
                          ))}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          )}
        </div>
      )}

      {tab === "multivariate" && (
        <div className={`rounded-2xl border p-5 ${cardCls}`}>
          <div className="flex items-center gap-2">
            <Layers className="h-4 w-4 text-[#7955D9]" />
            <h3 className="text-sm font-bold">Multivariate PCA & K-Means Cluster Analysis (Scikit-learn)</h3>
          </div>
          {multiResult?.available ? (
            <div className="mt-4 space-y-4">
              <p className="text-xs text-[#8290A5]">
                Analyzed <b>{multiResult.rows_analyzed}</b> complete rows across{" "}
                <b>{multiResult.features_used.join(", ")}</b>. PCA variance explained:{" "}
                <b>{multiResult.pca_variance_pct.map((v: number, i: number) => `PC${i + 1}: ${v}%`).join(" | ")}</b>
              </p>
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead>
                    <tr className="border-b border-[#E8EDF4] bg-[#F6F8FC] text-[#8290A5]">
                      {Object.keys(multiResult.cluster_profiles[0] || {}).map((k) => (
                        <th key={k} className="px-3 py-2 font-semibold">
                          {k}
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {multiResult.cluster_profiles.map((row: any, i: number) => (
                      <tr key={i} className="border-b border-[#F1F5F9]">
                        {Object.keys(multiResult.cluster_profiles[0] || {}).map((k) => (
                          <td key={k} className="px-3 py-2 font-medium">
                            {String(row[k])}
                          </td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          ) : (
            <p className="mt-3 text-xs text-[#8290A5]">{multiResult?.reason || "Need 2+ numeric columns for multivariate modeling."}</p>
          )}
        </div>
      )}

      {tab === "quality" && analysis && (
        <div className="space-y-4">
          <div className="grid grid-cols-1 gap-4 md:grid-cols-4">
            <div className={`rounded-2xl border p-4 ${cardCls}`}>
              <div className="text-xs text-[#8290A5]">Completeness</div>
              <div className="mt-1 text-2xl font-bold text-[#21A67A]">{analysis.quality_audit.completeness_pct}%</div>
            </div>
            <div className={`rounded-2xl border p-4 ${cardCls}`}>
              <div className="text-xs text-[#8290A5]">Missing Cells</div>
              <div className="mt-1 text-2xl font-bold">{analysis.quality_audit.missing_cells}</div>
            </div>
            <div className={`rounded-2xl border p-4 ${cardCls}`}>
              <div className="text-xs text-[#8290A5]">Duplicate Rows</div>
              <div className="mt-1 text-2xl font-bold">{analysis.quality_audit.duplicate_rows}</div>
            </div>
            <div className={`rounded-2xl border p-4 ${cardCls}`}>
              <div className="text-xs text-[#8290A5]">Type Mismatches</div>
              <div className="mt-1 text-2xl font-bold">{analysis.quality_audit.type_mismatches.length}</div>
            </div>
          </div>

          <div className={`rounded-2xl border p-5 ${cardCls}`}>
            <h3 className="text-sm font-bold">Outlier Detection (1.5 × IQR & Z-Score &gt; 3σ)</h3>
            {analysis.outliers?.length === 0 ? (
              <div className="mt-3 flex items-center gap-2 text-xs text-[#21A67A]">
                <CheckCircle2 className="h-4 w-4" /> No outliers flagged across numeric columns.
              </div>
            ) : (
              <div className="mt-3 overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead>
                    <tr className="border-b border-[#E8EDF4] text-[#8290A5]">
                      {Object.keys(analysis.outliers[0]).map((h) => (
                        <th key={h} className="px-2.5 py-2 font-semibold">
                          {h}
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {analysis.outliers.map((r: any) => (
                      <tr key={r.Column} className="border-b border-[#F1F5F9]">
                        {Object.keys(analysis.outliers[0]).map((h) => (
                          <td key={h} className="px-2.5 py-2">
                            {r[h] === null ? "—" : String(r[h])}
                          </td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>

          {analysis.sensitive_columns?.length > 0 && (
            <div className="flex items-start gap-2.5 rounded-2xl border border-amber-200 bg-amber-50 p-4 text-xs text-amber-900">
              <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0" />
              <div>
                <p className="font-semibold">Sensitive / PII Columns Detected</p>
                <p className="mt-0.5">
                  {analysis.sensitive_columns.map((s: any) => `${s.column} (${s.reason})`).join(" • ")}
                </p>
              </div>
            </div>
          )}
          {analysis.quality_audit.whitespace_issues?.length > 0 && (
            <div className="flex items-start gap-2.5 rounded-2xl border border-[#E8EDF4] bg-white p-4 text-xs">
              <AlertTriangle className="mt-0.5 h-4 w-4 text-amber-500" />
              <span>
                Leading/trailing whitespace found in: <b>{analysis.quality_audit.whitespace_issues.join(", ")}</b>
              </span>
            </div>
          )}
        </div>
      )}
    </div>
  );
};

