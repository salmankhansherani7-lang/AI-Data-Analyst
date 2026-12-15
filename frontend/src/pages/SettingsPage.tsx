import React, { useEffect, useState } from "react";
import { CheckCircle2, KeyRound, ShieldCheck, Sparkles, XCircle } from "lucide-react";
import { getSettings, testGeminiHealth, updateSettings } from "../api/client";
import type { AppSettings } from "../types";

interface SettingsPageProps {
  onSettingsUpdated: (settings: AppSettings) => void;
  darkMode: boolean;
}

export const SettingsPage: React.FC<SettingsPageProps> = ({ onSettingsUpdated, darkMode }) => {
  const [settings, setSettings] = useState<AppSettings>({
    theme: "light",
    gemini_model: "gemini-2.5-flash",
    redact_sensitive: true,
    user_name: "Data Analyst",
    user_email: "",
    user_role: "Analytics Workspace",
  });
  const [availableModels, setAvailableModels] = useState<string[]>([
    "gemini-2.5-flash",
    "gemini-2.0-flash",
    "gemini-2.5-pro",
    "gemini-3.8-flash",
  ]);
  const [maskedKey, setMaskedKey] = useState("Not configured");
  const [sessionKey, setSessionKey] = useState("");
  const [saving, setSaving] = useState(false);
  const [saveMsg, setSaveMsg] = useState<string | null>(null);
  const [health, setHealth] = useState<{ connected: boolean; message: string } | null>(null);
  const [testing, setTesting] = useState(false);

  useEffect(() => {
    getSettings().then((res) => {
      setSettings(res.settings);
      setMaskedKey(res.gemini_key_masked);
      setAvailableModels(res.available_models);
    });
  }, []);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setSaveMsg(null);
    try {
      const res = await updateSettings({
        ...settings,
        session_api_key: sessionKey || undefined,
      });
      setSettings(res.settings);
      setMaskedKey(res.gemini_key_masked);
      onSettingsUpdated(res.settings);
      setSaveMsg("Settings saved cleanly.");
    } finally {
      setSaving(false);
    }
  };

  const handleTestConnection = async () => {
    setTesting(true);
    setHealth(null);
    try {
      const res = await testGeminiHealth(sessionKey || undefined, settings.gemini_model);
      setHealth({ connected: res.connected, message: res.message });
    } catch (err: any) {
      setHealth({ connected: false, message: err?.message || "Connection test failed." });
    } finally {
      setTesting(false);
    }
  };

  const cardCls = darkMode
    ? "border-slate-800 bg-slate-900 text-slate-100"
    : "border-[#E8EDF4] bg-white text-[#17243A] shadow-[0_2px_12px_rgba(23,36,58,0.04)]";

  return (
    <form onSubmit={handleSave} className="mx-auto max-w-4xl space-y-5">
      {/* User Profile & Appearance */}
      <div className={`space-y-4 rounded-2xl border p-5 ${cardCls}`}>
        <h3 className="text-sm font-bold">User Profile & Theme Preferences</h3>
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
          <div>
            <label className="text-[11px] font-semibold text-[#8290A5]">Display Name</label>
            <input
              value={settings.user_name}
              onChange={(e) => setSettings({ ...settings, user_name: e.target.value })}
              className="mt-1 w-full rounded-xl border border-[#E8EDF4] bg-[#F6F8FC] px-3 py-2 text-xs text-[#17243A]"
            />
          </div>
          <div>
            <label className="text-[11px] font-semibold text-[#8290A5]">Email</label>
            <input
              value={settings.user_email}
              onChange={(e) => setSettings({ ...settings, user_email: e.target.value })}
              placeholder="name@company.com"
              className="mt-1 w-full rounded-xl border border-[#E8EDF4] bg-[#F6F8FC] px-3 py-2 text-xs text-[#17243A]"
            />
          </div>
          <div>
            <label className="text-[11px] font-semibold text-[#8290A5]">Theme Mode</label>
            <select
              value={settings.theme}
              onChange={(e) => {
                const next = { ...settings, theme: e.target.value as "light" | "dark" };
                setSettings(next);
                onSettingsUpdated(next);
              }}
              className="mt-1 w-full rounded-xl border border-[#E8EDF4] bg-white px-3 py-2 text-xs text-[#17243A]"
            >
              <option value="light">Light Theme (Default)</option>
              <option value="dark">Dark Theme</option>
            </select>
          </div>
        </div>
      </div>

      {/* Gemini API Configuration & Diagnostics */}
      <div className={`space-y-4 rounded-2xl border p-5 ${cardCls}`}>
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Sparkles className="h-4 w-4 text-[#7955D9]" />
            <h3 className="text-sm font-bold">Google Gemini AI Configuration</h3>
          </div>
          <span className="inline-flex items-center gap-1.5 rounded-lg bg-[#EEF3FD] px-2.5 py-1 text-xs font-semibold text-[#3765E8]">
            <KeyRound className="h-3.5 w-3.5" />
            Key Status: {maskedKey}
          </span>
        </div>

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <div>
            <label className="text-[11px] font-semibold text-[#8290A5]">Gemini Model</label>
            <select
              value={settings.gemini_model}
              onChange={(e) => setSettings({ ...settings, gemini_model: e.target.value })}
              className="mt-1 w-full rounded-xl border border-[#E8EDF4] bg-white px-3 py-2 text-xs text-[#17243A]"
            >
              {availableModels.map((m) => (
                <option key={m} value={m}>
                  {m}
                </option>
              ))}
            </select>
            <p className="mt-1 text-[11px] text-[#8290A5]">
              Includes automatic fallback across supported Gemini models if one model ID is unavailable.
            </p>
          </div>
          <div>
            <label className="text-[11px] font-semibold text-[#8290A5]">
              Session-Only Gemini API Key (Not written to disk or Git)
            </label>
            <input
              type="password"
              value={sessionKey}
              onChange={(e) => setSessionKey(e.target.value)}
              placeholder="Paste GEMINI_API_KEY for this session or set .env"
              className="mt-1 w-full rounded-xl border border-[#E8EDF4] bg-[#F6F8FC] px-3 py-2 text-xs text-[#17243A]"
            />
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <button
            type="button"
            disabled={testing}
            onClick={handleTestConnection}
            className="rounded-xl border border-[#3765E8] px-4 py-2 text-xs font-semibold text-[#3765E8] hover:bg-[#EEF3FD]"
          >
            {testing ? "Testing Gemini Connection..." : "Test Connection & Model Health"}
          </button>
          <button
            type="submit"
            disabled={saving}
            className="rounded-xl bg-[#3765E8] px-5 py-2 text-xs font-semibold text-white hover:bg-[#2954D1]"
          >
            {saving ? "Saving..." : "Save Settings"}
          </button>
        </div>

        {health && (
          <div
            className={`flex items-center gap-2 rounded-xl px-3.5 py-2.5 text-xs font-medium ${
              health.connected ? "bg-[#E9F7F2] text-[#21A67A]" : "bg-red-50 text-red-700"
            }`}
          >
            {health.connected ? <CheckCircle2 className="h-4 w-4 shrink-0" /> : <XCircle className="h-4 w-4 shrink-0" />}
            <span>{health.message}</span>
          </div>
        )}

        {saveMsg && <div className="rounded-xl bg-[#EEF3FD] px-3.5 py-2 text-xs font-semibold text-[#3765E8]">{saveMsg}</div>}
      </div>

      {/* Security & Privacy */}
      <div className={`space-y-3 rounded-2xl border p-5 ${cardCls}`}>
        <div className="flex items-center gap-2">
          <ShieldCheck className="h-4 w-4 text-[#21A67A]" />
          <h3 className="text-sm font-bold">Privacy & Data Processing Controls</h3>
        </div>
        <label className="flex items-center gap-2.5 text-xs">
          <input
            type="checkbox"
            checked={settings.redact_sensitive}
            onChange={(e) => setSettings({ ...settings, redact_sensitive: e.target.checked })}
          />
          Automatically mask detected PII/sensitive columns (email, phone, card numbers, SSN) before sending sample rows to Gemini
        </label>
      </div>
    </form>
  );
};

