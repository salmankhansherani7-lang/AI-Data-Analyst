import React from "react";
import { AlertCircle, Award, BarChart2, Columns, Database, Layers, Tag, TrendingUp } from "lucide-react";
import type { KpiItem } from "../types";

const COLOR_STYLES: Record<
  KpiItem["color"],
  { bg: string; text: string; stroke: string; fill: string }
> = {
  blue: { bg: "bg-[#EEF3FD]", text: "text-[#3765E8]", stroke: "#3765E8", fill: "rgba(55,101,232,0.12)" },
  green: { bg: "bg-[#E9F7F2]", text: "text-[#21A67A]", stroke: "#21A67A", fill: "rgba(33,166,122,0.12)" },
  purple: { bg: "bg-[#F3EFFC]", text: "text-[#7955D9]", stroke: "#7955D9", fill: "rgba(121,85,217,0.12)" },
  teal: { bg: "bg-[#EAF8F7]", text: "text-[#35B6B1]", stroke: "#35B6B1", fill: "rgba(53,182,177,0.12)" },
};

function renderIcon(iconName: string, cls: string) {
  switch (iconName) {
    case "trending-up":
      return <TrendingUp className={cls} />;
    case "bar-chart-2":
      return <BarChart2 className={cls} />;
    case "award":
      return <Award className={cls} />;
    case "layers":
      return <Layers className={cls} />;
    case "tag":
      return <Tag className={cls} />;
    case "columns":
      return <Columns className={cls} />;
    case "alert-circle":
      return <AlertCircle className={cls} />;
    default:
      return <Database className={cls} />;
  }
}

function buildSparklinePath(values: number[]): { line: string; area: string } {
  if (!values || values.length < 2) return { line: "", area: "" };
  const w = 88;
  const h = 28;
  const min = Math.min(...values);
  const max = Math.max(...values);
  const span = max - min || 1;
  const pts = values.map((v, i) => {
    const x = (i / (values.length - 1)) * w;
    const y = h - 3 - ((v - min) / span) * (h - 6);
    return `${x.toFixed(1)},${y.toFixed(1)}`;
  });
  const line = `M ${pts.join(" L ")}`;
  const area = `${line} L ${w},${h} L 0,${h} Z`;
  return { line, area };
}

export const KpiCard: React.FC<{ item: KpiItem; darkMode?: boolean }> = ({ item, darkMode }) => {
  const palette = COLOR_STYLES[item.color] || COLOR_STYLES.blue;
  const { line, area } = buildSparklinePath(item.sparkline);

  return (
    <div
      className={`flex flex-col justify-between rounded-2xl border p-4 transition-all duration-150 ${
        darkMode
          ? "border-slate-700/80 bg-slate-900"
          : "border-[#E8EDF4] bg-white shadow-[0_2px_12px_rgba(23,36,58,0.04)] hover:shadow-[0_6px_18px_rgba(23,36,58,0.07)]"
      }`}
    >
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="truncate text-xs font-medium text-[#8290A5]">{item.label}</p>
          <p className={`mt-1 text-2xl font-bold tracking-tight ${darkMode ? "text-white" : "text-[#17243A]"}`}>
            {item.value}
          </p>
        </div>
        <div className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-xl ${palette.bg}`}>
          {renderIcon(item.icon, `h-5 w-5 ${palette.text}`)}
        </div>
      </div>

      <div className="mt-3 flex items-end justify-between gap-2">
        <span className="truncate text-xs text-[#8290A5]">{item.subtitle}</span>
        {line && (
          <svg width="88" height="28" viewBox="0 0 88 28" className="shrink-0 overflow-visible">
            <path d={area} fill={palette.fill} />
            <path d={line} fill="none" stroke={palette.stroke} strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
          </svg>
        )}
      </div>
    </div>
  );
};

