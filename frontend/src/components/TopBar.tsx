import React, { useState } from "react";
import { Bell, Calendar, ChevronDown, Plus, Search, Sparkles, User } from "lucide-react";
import type { DatasetListItem, PageId } from "../types";

interface TopBarProps {
  pageTitle: string;
  datasets: DatasetListItem[];
  activeDatasetId: string | null;
  onSelectDataset: (id: string) => void;
  searchQuery: string;
  onSearchChange: (val: string) => void;
  onNewAnalysis: () => void;
  onNavigate: (page: PageId) => void;
  notifications: string[];
  userName: string;
  dateBounds?: { column: string; min: string; max: string } | null;
  dateFilter: { start: string; end: string };
  onDateFilterChange: (next: { start: string; end: string }) => void;
  darkMode?: boolean;
  onToggleAiDrawer?: () => void;
  showAiDrawerBtn?: boolean;
}

export const TopBar: React.FC<TopBarProps> = ({
  pageTitle,
  datasets,
  activeDatasetId,
  onSelectDataset,
  searchQuery,
  onSearchChange,
  onNewAnalysis,
  onNavigate,
  notifications,
  userName,
  dateBounds,
  dateFilter,
  onDateFilterChange,
  darkMode,
  onToggleAiDrawer,
  showAiDrawerBtn,
}) => {
  const [notifOpen, setNotifOpen] = useState(false);
  const [dateOpen, setDateOpen] = useState(false);

  return (
    <header
      className={`sticky top-0 z-30 flex h-16 items-center justify-between gap-4 border-b px-6 backdrop-blur-md ${
        darkMode ? "border-slate-800 bg-slate-900/90 text-white" : "border-[#E8EDF4] bg-white/95 text-[#17243A]"
      }`}
    >
      <div className="flex min-w-0 items-center gap-4">
        <h1 className="truncate text-lg font-bold tracking-tight">{pageTitle}</h1>
        <div
          className={`hidden items-center gap-2 rounded-xl border px-3 py-1.5 md:flex ${
            darkMode ? "border-slate-700 bg-slate-800" : "border-[#E8EDF4] bg-[#F6F8FC]"
          }`}
        >
          <Search className="h-4 w-4 text-[#8290A5]" />
          <input
            value={searchQuery}
            onChange={(e) => onSearchChange(e.target.value)}
            placeholder="Search records or history..."
            className="w-48 bg-transparent text-xs outline-none placeholder:text-[#8290A5] lg:w-64"
          />
        </div>
      </div>

      <div className="flex items-center gap-2.5">
        {/* Dataset Selector */}
        <div className="relative">
          <select
            value={activeDatasetId || ""}
            onChange={(e) => e.target.value && onSelectDataset(e.target.value)}
            aria-label="Active dataset"
            className={`max-w-[200px] appearance-none rounded-xl border py-2 pl-3 pr-8 text-xs font-medium outline-none transition ${
              darkMode
                ? "border-slate-700 bg-slate-800 text-slate-100"
                : "border-[#E8EDF4] bg-white text-[#17243A] hover:border-[#3765E8]"
            }`}
          >
            {datasets.length === 0 ? (
              <option value="">No dataset uploaded</option>
            ) : (
              datasets.map((ds) => (
                <option key={ds.id} value={ds.id}>
                  {ds.name} ({ds.row_count.toLocaleString()} rows)
                </option>
              ))
            )}
          </select>
          <ChevronDown className="pointer-events-none absolute right-2.5 top-2.5 h-3.5 w-3.5 text-[#8290A5]" />
        </div>

        {/* Optional Date Filter */}
        {dateBounds && (
          <div className="relative">
            <button
              onClick={() => setDateOpen((p) => !p)}
              className={`hidden items-center gap-1.5 rounded-xl border px-3 py-2 text-xs font-medium sm:inline-flex ${
                dateFilter.start || dateFilter.end
                  ? "border-[#3765E8] bg-[#EEF3FD] text-[#3765E8]"
                  : darkMode
                  ? "border-slate-700 bg-slate-800 text-slate-200"
                  : "border-[#E8EDF4] bg-white text-[#17243A]"
              }`}
            >
              <Calendar className="h-3.5 w-3.5" />
              <span>Date Filter</span>
            </button>
            {dateOpen && (
              <div
                className={`absolute right-0 z-40 mt-2 w-64 rounded-2xl border p-3 shadow-xl ${
                  darkMode ? "border-slate-700 bg-slate-800 text-slate-100" : "border-[#E8EDF4] bg-white text-[#17243A]"
                }`}
              >
                <p className="mb-2 text-xs font-semibold">Filter by {dateBounds.column}</p>
                <div className="space-y-2">
                  <div>
                    <label className="text-[11px] text-[#8290A5]">Start Date</label>
                    <input
                      type="date"
                      min={dateBounds.min}
                      max={dateBounds.max}
                      value={dateFilter.start}
                      onChange={(e) => onDateFilterChange({ ...dateFilter, start: e.target.value })}
                      className="mt-0.5 w-full rounded-lg border border-[#E8EDF4] bg-transparent px-2 py-1 text-xs"
                    />
                  </div>
                  <div>
                    <label className="text-[11px] text-[#8290A5]">End Date</label>
                    <input
                      type="date"
                      min={dateBounds.min}
                      max={dateBounds.max}
                      value={dateFilter.end}
                      onChange={(e) => onDateFilterChange({ ...dateFilter, end: e.target.value })}
                      className="mt-0.5 w-full rounded-lg border border-[#E8EDF4] bg-transparent px-2 py-1 text-xs"
                    />
                  </div>
                  <div className="flex justify-between pt-1">
                    <button
                      onClick={() => {
                        onDateFilterChange({ start: "", end: "" });
                        setDateOpen(false);
                      }}
                      className="text-xs text-[#8290A5] hover:text-[#17243A]"
                    >
                      Reset
                    </button>
                    <button
                      onClick={() => setDateOpen(false)}
                      className="rounded-lg bg-[#3765E8] px-3 py-1 text-xs font-medium text-white"
                    >
                      Done
                    </button>
                  </div>
                </div>
              </div>
            )}
          </div>
        )}

        {/* Ask AI Drawer Toggle */}
        {showAiDrawerBtn && onToggleAiDrawer && (
          <button
            onClick={onToggleAiDrawer}
            className="hidden items-center gap-1.5 rounded-xl border border-[#E8EDF4] bg-[#F3EFFC] px-3 py-2 text-xs font-semibold text-[#7955D9] transition hover:bg-[#EAE3FA] lg:inline-flex"
          >
            <Sparkles className="h-3.5 w-3.5" />
            <span>Ask AI</span>
          </button>
        )}

        {/* Notifications */}
        <div className="relative">
          <button
            onClick={() => setNotifOpen((p) => !p)}
            aria-label="Notifications"
            className={`relative rounded-xl border p-2 transition ${
              darkMode ? "border-slate-700 bg-slate-800 hover:bg-slate-700" : "border-[#E8EDF4] bg-white hover:bg-[#F6F8FC]"
            }`}
          >
            <Bell className="h-4 w-4 text-[#8290A5]" />
            {notifications.length > 0 && (
              <span className="absolute right-1.5 top-1.5 h-2 w-2 rounded-full bg-[#3765E8]" />
            )}
          </button>
          {notifOpen && (
            <div
              className={`absolute right-0 z-40 mt-2 w-72 rounded-2xl border p-3 shadow-xl ${
                darkMode ? "border-slate-700 bg-slate-800 text-slate-100" : "border-[#E8EDF4] bg-white text-[#17243A]"
              }`}
            >
              <p className="mb-2 text-xs font-semibold">Activity & Alerts</p>
              {notifications.length === 0 ? (
                <p className="text-xs text-[#8290A5]">No alerts for the active dataset.</p>
              ) : (
                <ul className="space-y-1.5">
                  {notifications.slice(0, 5).map((n, i) => (
                    <li key={i} className="rounded-lg bg-[#F6F8FC] px-2.5 py-1.5 text-xs text-[#17243A]">
                      {n}
                    </li>
                  ))}
                </ul>
              )}
            </div>
          )}
        </div>

        {/* Profile */}
        <button
          onClick={() => onNavigate("settings")}
          title={userName}
          className={`hidden h-9 w-9 items-center justify-center rounded-full border text-xs font-bold sm:flex ${
            darkMode ? "border-slate-700 bg-slate-800 text-white" : "border-[#E8EDF4] bg-[#EEF3FD] text-[#3765E8]"
          }`}
        >
          {userName ? userName.slice(0, 2).toUpperCase() : <User className="h-4 w-4" />}
        </button>

        {/* New Analysis CTA */}
        <button
          onClick={onNewAnalysis}
          className="inline-flex items-center gap-1.5 rounded-xl bg-[#3765E8] px-3.5 py-2 text-xs font-semibold text-white shadow-sm transition hover:bg-[#2954D1]"
        >
          <Plus className="h-4 w-4" />
          <span>New Analysis</span>
        </button>
      </div>
    </header>
  );
};

