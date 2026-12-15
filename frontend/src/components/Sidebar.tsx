import React from "react";
import {
  Activity,
  BarChart3,
  ChevronLeft,
  ChevronRight,
  Database,
  FileDown,
  HelpCircle,
  History,
  LayoutDashboard,
  MessageSquareText,
  Settings,
  Sparkles,
  User,
} from "lucide-react";
import type { PageId } from "../types";

interface SidebarProps {
  activePage: PageId;
  onNavigate: (page: PageId) => void;
  collapsed: boolean;
  onToggleCollapse: () => void;
  userName: string;
  userRole: string;
}

const NAV_ITEMS: { id: PageId; label: string; icon: React.ComponentType<{ className?: string }> }[] = [
  { id: "overview", label: "Overview", icon: LayoutDashboard },
  { id: "data", label: "Data Management", icon: Database },
  { id: "analysis", label: "Data Analysis", icon: Activity },
  { id: "visualizations", label: "Visualizations", icon: BarChart3 },
  { id: "ai-assistant", label: "AI Assistant", icon: MessageSquareText },
  { id: "insights", label: "AI Insights", icon: Sparkles },
  { id: "reports", label: "Reports & Exports", icon: FileDown },
  { id: "history", label: "History", icon: History },
  { id: "settings", label: "Settings", icon: Settings },
  { id: "help", label: "Help & Docs", icon: HelpCircle },
];

export const Sidebar: React.FC<SidebarProps> = ({
  activePage,
  onNavigate,
  collapsed,
  onToggleCollapse,
  userName,
  userRole,
}) => {
  return (
    <aside
      className={`fixed inset-y-0 left-0 z-40 flex flex-col bg-[#172B4D] text-white transition-all duration-200 ${
        collapsed ? "w-[74px]" : "w-[248px]"
      }`}
    >
      {/* Brand Header */}
      <div className="flex h-16 items-center justify-between border-b border-white/10 px-4">
        <div className="flex items-center gap-2.5 overflow-hidden">
          <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-gradient-to-br from-[#3765E8] to-[#7955D9] shadow-md">
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="white" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round">
              <path d="M3 3v18h18" />
              <path d="M7 15l4-4 3 3 6-6" />
            </svg>
          </div>
          {!collapsed && (
            <div className="min-w-0">
              <div className="truncate text-sm font-bold tracking-tight text-white">AI Data Analyst</div>
              <div className="truncate text-[11px] text-slate-300/80">Analytics Studio</div>
            </div>
          )}
        </div>
        <button
          onClick={onToggleCollapse}
          title={collapsed ? "Expand sidebar" : "Collapse sidebar"}
          className="rounded-lg p-1.5 text-slate-300 transition hover:bg-white/10 hover:text-white"
        >
          {collapsed ? <ChevronRight className="h-4 w-4" /> : <ChevronLeft className="h-4 w-4" />}
        </button>
      </div>

      {/* Navigation */}
      <nav className="flex-1 space-y-1 overflow-y-auto px-2.5 py-4">
        {NAV_ITEMS.map((item) => {
          const Icon = item.icon;
          const active = activePage === item.id;
          return (
            <button
              key={item.id}
              onClick={() => onNavigate(item.id)}
              title={collapsed ? item.label : undefined}
              className={`group flex w-full items-center gap-3 rounded-xl px-3 py-2.5 text-left text-[13.5px] font-medium transition-all ${
                active
                  ? "bg-[#3765E8] text-white shadow-[0_4px_14px_rgba(55,101,232,0.45)]"
                  : "text-slate-300 hover:bg-white/10 hover:text-white"
              }`}
            >
              <Icon className={`h-[18px] w-[18px] shrink-0 ${active ? "text-white" : "text-slate-300 group-hover:text-white"}`} />
              {!collapsed && <span className="truncate">{item.label}</span>}
            </button>
          );
        })}
      </nav>

      {/* Bottom User Profile */}
      <div className="border-t border-white/10 p-3">
        <button
          onClick={() => onNavigate("settings")}
          className="flex w-full items-center gap-2.5 rounded-xl bg-white/5 p-2 text-left transition hover:bg-white/10"
        >
          <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-gradient-to-br from-[#35B6B1] to-[#3765E8] text-xs font-bold text-white">
            {userName ? userName.slice(0, 2).toUpperCase() : <User className="h-4 w-4" />}
          </div>
          {!collapsed && (
            <div className="min-w-0">
              <div className="truncate text-xs font-semibold text-white">{userName || "Data Analyst"}</div>
              <div className="truncate text-[11px] text-slate-300/80">{userRole || "Workspace"}</div>
            </div>
          )}
        </button>
      </div>
    </aside>
  );
};

