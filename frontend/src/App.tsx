import React, { useCallback, useEffect, useState } from "react";
import { X } from "lucide-react";
import {
  deleteDataset,
  getDatasetOverview,
  getSettings,
  listDatasets,
} from "./api/client";
import { Sidebar } from "./components/Sidebar";
import { TopBar } from "./components/TopBar";
import { UploadDropzone } from "./components/UploadDropzone";
import { AiAssistantPage } from "./pages/AiAssistantPage";
import { AiInsightsPage } from "./pages/AiInsightsPage";
import { DataAnalysisPage } from "./pages/DataAnalysisPage";
import { DataManagementPage } from "./pages/DataManagementPage";
import { HelpPage } from "./pages/HelpPage";
import { HistoryPage } from "./pages/HistoryPage";
import { OverviewPage } from "./pages/OverviewPage";
import { ReportsPage } from "./pages/ReportsPage";
import { SettingsPage } from "./pages/SettingsPage";
import { VisualizationsPage } from "./pages/VisualizationsPage";
import type { AppSettings, ChartConfig, DatasetListItem, OverviewResponse, PageId } from "./types";

const PAGE_TITLES: Record<PageId, string> = {
  overview: "Overview",
  data: "Data Management",
  analysis: "Data Analysis",
  visualizations: "Visualization Studio",
  "ai-assistant": "AI Data Analyst Assistant",
  insights: "AI Insights & Recommendations",
  reports: "Reports & Export Center",
  history: "Session History",
  settings: "Settings & API Diagnostics",
  help: "Help & Documentation",
};

export function App() {
  const [activePage, setActivePage] = useState<PageId>("overview");
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [datasets, setDatasets] = useState<DatasetListItem[]>([]);
  const [activeDatasetId, setActiveDatasetId] = useState<string | null>(null);
  const [overview, setOverview] = useState<OverviewResponse | null>(null);
  const [overviewLoading, setOverviewLoading] = useState(false);

  const [globalSearch, setGlobalSearch] = useState("");
  const [dateFilter, setDateFilter] = useState({ start: "", end: "" });
  const [aiDrawerOpen, setAiDrawerOpen] = useState(true);
  const [uploadModalOpen, setUploadModalOpen] = useState(false);
  const [explainConfig, setExplainConfig] = useState<ChartConfig | null>(null);

  const [settings, setSettings] = useState<AppSettings>({
    theme: "light",
    gemini_model: "gemini-2.5-flash",
    redact_sensitive: true,
    user_name: "Data Analyst",
    user_email: "",
    user_role: "Analytics Workspace",
  });

  const darkMode = settings.theme === "dark";

  const refreshDatasets = useCallback(async (preferredId?: string | null) => {
    const list = await listDatasets();
    setDatasets(list);
    if (preferredId && list.some((d) => d.id === preferredId)) {
      setActiveDatasetId(preferredId);
    } else if (list.length > 0 && (!activeDatasetId || !list.some((d) => d.id === activeDatasetId))) {
      setActiveDatasetId(list[0].id);
    } else if (list.length === 0) {
      setActiveDatasetId(null);
      setOverview(null);
    }
  }, [activeDatasetId]);

  const loadOverview = useCallback(async (id: string) => {
    setOverviewLoading(true);
    try {
      const ov = await getDatasetOverview(id, {
        themeMode: settings.theme,
        dateCol: overview?.date_bounds?.column,
        dateStart: dateFilter.start || undefined,
        dateEnd: dateFilter.end || undefined,
      });
      setOverview(ov);
    } catch {
      setOverview(null);
    } finally {
      setOverviewLoading(false);
    }
  }, [settings.theme, dateFilter.start, dateFilter.end, overview?.date_bounds?.column]);

  useEffect(() => {
    getSettings()
      .then((res) => setSettings(res.settings))
      .catch(() => {});
    refreshDatasets();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    if (activeDatasetId) {
      loadOverview(activeDatasetId);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [activeDatasetId, settings.theme, dateFilter.start, dateFilter.end]);

  const handleUploaded = async (items: DatasetListItem[]) => {
    const newestId = items[items.length - 1]?.id || null;
    setDateFilter({ start: "", end: "" });
    await refreshDatasets(newestId);
    if (newestId) {
      await loadOverview(newestId);
    }
    setUploadModalOpen(false);
  };

  const handleDeleteDataset = async (id: string) => {
    await deleteDataset(id);
    await refreshDatasets();
  };

  const notifications = overview?.dataset?.warnings || [];

  return (
    <div className={`min-h-screen ${darkMode ? "bg-slate-950 text-slate-100" : "bg-[#F6F8FC] text-[#17243A]"}`}>
      <Sidebar
        activePage={activePage}
        onNavigate={setActivePage}
        collapsed={sidebarCollapsed}
        onToggleCollapse={() => setSidebarCollapsed((c) => !c)}
        userName={settings.user_name}
        userRole={settings.user_role}
      />

      <div className={`transition-all duration-200 ${sidebarCollapsed ? "pl-[74px]" : "pl-[248px]"}`}>
        <TopBar
          pageTitle={PAGE_TITLES[activePage]}
          datasets={datasets}
          activeDatasetId={activeDatasetId}
          onSelectDataset={(id) => {
            setDateFilter({ start: "", end: "" });
            setActiveDatasetId(id);
          }}
          searchQuery={globalSearch}
          onSearchChange={(val) => {
            setGlobalSearch(val);
            if (val && activePage === "overview") {
              setActivePage("data");
            }
          }}
          onNewAnalysis={() => setUploadModalOpen(true)}
          onNavigate={setActivePage}
          notifications={notifications}
          userName={settings.user_name}
          dateBounds={overview?.date_bounds}
          dateFilter={dateFilter}
          onDateFilterChange={setDateFilter}
          darkMode={darkMode}
          showAiDrawerBtn={activePage === "overview" && !!overview}
          onToggleAiDrawer={() => setAiDrawerOpen((o) => !o)}
        />

        <main className="p-6">
          {activePage === "overview" && (
            <OverviewPage
              overview={overview}
              loading={overviewLoading}
              onUploaded={handleUploaded}
              onNavigate={setActivePage}
              onExplainChart={(cfg) => {
                setExplainConfig(cfg);
                if (!aiDrawerOpen) setAiDrawerOpen(true);
              }}
              aiDrawerOpen={aiDrawerOpen}
              darkMode={darkMode}
            />
          )}

          {activePage === "data" && (
            <DataManagementPage
              datasets={datasets}
              activeDatasetId={activeDatasetId}
              overview={overview}
              onSelectDataset={setActiveDatasetId}
              onDeleteDataset={handleDeleteDataset}
              onUploaded={handleUploaded}
              onRefreshOverview={() => activeDatasetId && loadOverview(activeDatasetId)}
              globalSearch={globalSearch}
              darkMode={darkMode}
            />
          )}

          {activePage === "analysis" && (
            <DataAnalysisPage datasetId={activeDatasetId} overview={overview} darkMode={darkMode} />
          )}

          {activePage === "visualizations" && (
            <VisualizationsPage
              datasetId={activeDatasetId}
              overview={overview}
              darkMode={darkMode}
              onExplainChart={(cfg) => {
                setExplainConfig(cfg);
                setActivePage("ai-assistant");
              }}
            />
          )}

          {activePage === "ai-assistant" && (
            <AiAssistantPage
              datasetId={activeDatasetId}
              overview={overview}
              pendingExplainConfig={explainConfig}
              onClearExplainConfig={() => setExplainConfig(null)}
              darkMode={darkMode}
            />
          )}

          {activePage === "insights" && (
            <AiInsightsPage datasetId={activeDatasetId} overview={overview} darkMode={darkMode} />
          )}

          {activePage === "reports" && (
            <ReportsPage datasetId={activeDatasetId} overview={overview} darkMode={darkMode} />
          )}

          {activePage === "history" && (
            <HistoryPage
              onSelectDataset={setActiveDatasetId}
              onNavigate={setActivePage}
              darkMode={darkMode}
            />
          )}

          {activePage === "settings" && (
            <SettingsPage onSettingsUpdated={setSettings} darkMode={darkMode} />
          )}

          {activePage === "help" && <HelpPage darkMode={darkMode} />}
        </main>
      </div>

      {/* New Analysis Upload Modal */}
      {uploadModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/45 p-4 backdrop-blur-xs">
          <div className={`relative w-full max-w-2xl rounded-2xl p-6 shadow-2xl ${darkMode ? "bg-slate-900 text-white" : "bg-white text-[#17243A]"}`}>
            <button
              onClick={() => setUploadModalOpen(false)}
              className="absolute right-4 top-4 rounded-lg p-1.5 text-[#8290A5] hover:bg-[#F6F8FC]"
            >
              <X className="h-4 w-4" />
            </button>
            <h3 className="mb-4 text-base font-bold">New Analysis — Upload Your Files</h3>
            <UploadDropzone onUploaded={handleUploaded} darkMode={darkMode} />
          </div>
        </div>
      )}
    </div>
  );
}

export default App;
