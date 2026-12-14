"use client";

import React, { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { apiFetch, setToken } from "@/lib/api";
import { useTheme } from "@/components/ThemeProvider";

interface UserSettings {
  theme: "dark" | "light";
  ui_language: string;
  default_summary_mode: string;
  default_summary_length: string;
  default_output_language: string;
  data_retention_days: number;
}

export default function SettingsPage() {
  const router = useRouter();
  const { setTheme } = useTheme();
  const [settings, setSettings] = useState<UserSettings | null>(null);
  const [saved, setSaved] = useState(false);

  useEffect(() => {
    apiFetch<UserSettings>("/settings").then(setSettings);
  }, []);

  const save = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!settings) return;
    const updated = await apiFetch<UserSettings>("/settings", {
      method: "PATCH",
      body: JSON.stringify(settings),
    });
    setSettings(updated);
    setTheme(updated.theme);
    setSaved(true);
    setTimeout(() => setSaved(false), 2000);
  };

  const deleteAccount = async () => {
    if (!confirm("Delete your account, all uploaded documents, and all summaries permanently?")) return;
    await apiFetch("/auth/account", { method: "DELETE" });
    setToken(null);
    router.push("/");
  };

  if (!settings) return <div className="p-6 text-sm text-muted">Loading settings...</div>;

  return (
    <div className="max-w-3xl mx-auto p-6 space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Settings</h1>
        <p className="text-sm text-muted">Manage appearance, default summary preferences, and privacy.</p>
      </div>

      <form onSubmit={save} className="bs-card p-6 space-y-5">
        <div className="grid sm:grid-cols-2 gap-4 text-sm">
          <div className="space-y-1.5">
            <label className="text-xs text-muted">Appearance</label>
            <select
              value={settings.theme}
              onChange={(e) => setSettings({ ...settings, theme: e.target.value as "dark" | "light" })}
              className="bs-input"
            >
              <option value="dark">Dark Theme (Default)</option>
              <option value="light">Light Theme</option>
            </select>
          </div>

          <div className="space-y-1.5">
            <label className="text-xs text-muted">Default Summary Mode</label>
            <select
              value={settings.default_summary_mode}
              onChange={(e) => setSettings({ ...settings, default_summary_mode: e.target.value })}
              className="bs-input"
            >
              <option value="quick">Quick</option>
              <option value="standard">Standard</option>
              <option value="detailed">Detailed</option>
              <option value="executive">Executive</option>
              <option value="bullet_points">Bullet Points</option>
            </select>
          </div>

          <div className="space-y-1.5">
            <label className="text-xs text-muted">Default Output Language</label>
            <select
              value={settings.default_output_language}
              onChange={(e) => setSettings({ ...settings, default_output_language: e.target.value })}
              className="bs-input"
            >
              <option value="original">Original</option>
              <option value="en">English</option>
              <option value="uz">Uzbek</option>
              <option value="ru">Russian</option>
            </select>
          </div>

          <div className="space-y-1.5">
            <label className="text-xs text-muted">Data Retention (days)</label>
            <input
              type="number"
              min={1}
              max={3650}
              value={settings.data_retention_days}
              onChange={(e) => setSettings({ ...settings, data_retention_days: Number(e.target.value) })}
              className="bs-input"
            />
          </div>
        </div>

        <div className="flex items-center gap-3">
          <button type="submit" className="bs-btn-primary px-5 py-2.5 text-sm">
            Save Preferences
          </button>
          {saved && <span className="text-xs text-success">Preferences saved.</span>}
        </div>
      </form>

      <div className="bs-card p-6 border-red-500/30 space-y-3">
        <h2 className="font-semibold text-sm text-red-400">Danger Zone</h2>
        <p className="text-xs text-muted">
          Permanently remove your account, all stored files, embeddings, summaries, and chat history.
        </p>
        <button
          onClick={deleteAccount}
          className="px-4 py-2 rounded-lg text-xs font-medium bg-red-500/15 text-red-400 border border-red-500/30 hover:bg-red-500/25"
        >
          Delete Account &amp; All Data
        </button>
      </div>
    </div>
  );
}
