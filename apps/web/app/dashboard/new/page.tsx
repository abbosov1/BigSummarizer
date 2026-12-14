"use client";

import React, { useState } from "react";
import { useRouter } from "next/navigation";
import { FileUp, Globe, Sparkles } from "lucide-react";
import { apiFetch } from "@/lib/api";

export default function NewSummaryPage() {
  const router = useRouter();
  const [sourceTab, setSourceTab] = useState<"file" | "url">("file");
  const [file, setFile] = useState<File | null>(null);
  const [url, setUrl] = useState("");
  const [mode, setMode] = useState("executive");
  const [sourceLanguage, setSourceLanguage] = useState("auto");
  const [outputLanguage, setOutputLanguage] = useState("original");
  const [length, setLength] = useState("medium");
  const [outputFormat, setOutputFormat] = useState("structured");
  const [includeInsights, setIncludeInsights] = useState(true);
  const [includeCitations, setIncludeCitations] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleGenerate = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    setError(null);
    try {
      let docId: string;
      if (sourceTab === "file") {
        if (!file) throw new Error("Please select a document file to upload.");
        const form = new FormData();
        form.append("file", file);
        const doc = await apiFetch<{ id: string }>("/documents", {
          method: "POST",
          body: form,
        });
        docId = doc.id;
      } else {
        if (!url.trim()) throw new Error("Please enter a valid article URL.");
        const doc = await apiFetch<{ id: string }>("/documents/url", {
          method: "POST",
          body: JSON.stringify({ url: url.trim() }),
        });
        docId = doc.id;
      }

      const job = await apiFetch<{ id: string }>("/summaries", {
        method: "POST",
        body: JSON.stringify({
          document_id: docId,
          mode,
          length,
          output_format: outputFormat,
          source_language: sourceLanguage,
          output_language: outputLanguage,
          include_insights: includeInsights,
          include_citations: includeCitations,
        }),
      });
      router.push(`/dashboard/jobs/${job.id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to start summarization");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="max-w-4xl mx-auto p-6 space-y-6">
      <div>
        <h1 className="text-2xl font-bold">New Summary</h1>
        <p className="text-sm text-muted">
          Upload PDF, DOCX, TXT, Markdown, or HTML documents — or import a web article URL.
        </p>
      </div>

      <form onSubmit={handleGenerate} className="space-y-6">
        {/* Source Selector */}
        <div className="bs-card p-6 space-y-4">
          <div className="flex gap-2">
            <button
              type="button"
              onClick={() => setSourceTab("file")}
              className={`px-4 py-2 rounded-lg text-xs font-medium inline-flex items-center gap-2 ${
                sourceTab === "file" ? "bs-btn-primary" : "bs-btn-secondary"
              }`}
            >
              <FileUp className="w-4 h-4" /> Upload File
            </button>
            <button
              type="button"
              onClick={() => setSourceTab("url")}
              className={`px-4 py-2 rounded-lg text-xs font-medium inline-flex items-center gap-2 ${
                sourceTab === "url" ? "bs-btn-primary" : "bs-btn-secondary"
              }`}
            >
              <Globe className="w-4 h-4" /> Import URL
            </button>
          </div>

          {sourceTab === "file" ? (
            <label className="block border-2 border-dashed border-border hover:border-primary rounded-xl p-10 text-center cursor-pointer transition-colors">
              <input
                type="file"
                accept=".pdf,.docx,.txt,.md,.markdown,.html,.htm"
                className="hidden"
                onChange={(e) => setFile(e.target.files?.[0] || null)}
              />
              <FileUp className="w-8 h-8 mx-auto text-primary mb-3" />
              {file ? (
                <div>
                  <p className="text-sm font-medium">{file.name}</p>
                  <p className="text-xs text-muted mt-1">
                    {(file.size / 1024).toFixed(1)} KB • Ready to analyze
                  </p>
                </div>
              ) : (
                <div>
                  <p className="text-sm font-medium">Drag &amp; drop your document or click to browse</p>
                  <p className="text-xs text-muted mt-1">Supported: PDF, DOCX, TXT, MD, HTML (up to 50 MB)</p>
                </div>
              )}
            </label>
          ) : (
            <div className="space-y-2">
              <label className="text-xs font-medium text-muted">Public Article URL (SSRF-protected)</label>
              <input
                type="url"
                value={url}
                onChange={(e) => setUrl(e.target.value)}
                placeholder="https://example.org/research-article"
                className="bs-input text-sm"
              />
            </div>
          )}
        </div>

        {/* Configuration Panel */}
        <div className="bs-card p-6 space-y-5">
          <h2 className="font-semibold text-base">Summary Configuration</h2>

          <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4 text-sm">
            <div className="space-y-1.5">
              <label className="text-xs text-muted">Summary Mode</label>
              <select value={mode} onChange={(e) => setMode(e.target.value)} className="bs-input text-sm">
                <option value="quick">Quick Summary</option>
                <option value="standard">Standard Summary</option>
                <option value="detailed">Detailed Summary</option>
                <option value="bullet_points">Bullet Points</option>
                <option value="executive">Executive Summary</option>
                <option value="section_by_section">Section-by-Section</option>
                <option value="extractive">Extractive</option>
                <option value="abstractive">Abstractive</option>
              </select>
            </div>

            <div className="space-y-1.5">
              <label className="text-xs text-muted">Source Language</label>
              <select
                value={sourceLanguage}
                onChange={(e) => setSourceLanguage(e.target.value)}
                className="bs-input text-sm"
              >
                <option value="auto">Auto Detect</option>
                <option value="en">English</option>
                <option value="uz">Uzbek</option>
                <option value="ru">Russian</option>
              </select>
            </div>

            <div className="space-y-1.5">
              <label className="text-xs text-muted">Output Language</label>
              <select
                value={outputLanguage}
                onChange={(e) => setOutputLanguage(e.target.value)}
                className="bs-input text-sm"
              >
                <option value="original">Original Language</option>
                <option value="en">English</option>
                <option value="uz">Uzbek</option>
                <option value="ru">Russian</option>
              </select>
            </div>

            <div className="space-y-1.5">
              <label className="text-xs text-muted">Length</label>
              <select value={length} onChange={(e) => setLength(e.target.value)} className="bs-input text-sm">
                <option value="short">Short</option>
                <option value="medium">Medium</option>
                <option value="long">Long</option>
              </select>
            </div>

            <div className="space-y-1.5">
              <label className="text-xs text-muted">Output Format</label>
              <select
                value={outputFormat}
                onChange={(e) => setOutputFormat(e.target.value)}
                className="bs-input text-sm"
              >
                <option value="structured">Structured</option>
                <option value="paragraph">Paragraph</option>
                <option value="bullets">Bullets</option>
              </select>
            </div>
          </div>

          <div className="flex flex-wrap gap-6 pt-2 text-sm">
            <label className="inline-flex items-center gap-2 cursor-pointer">
              <input
                type="checkbox"
                checked={includeInsights}
                onChange={(e) => setIncludeInsights(e.target.checked)}
                className="accent-primary"
              />
              <span>Extract Key Insights &amp; Entities</span>
            </label>
            <label className="inline-flex items-center gap-2 cursor-pointer">
              <input
                type="checkbox"
                checked={includeCitations}
                onChange={(e) => setIncludeCitations(e.target.checked)}
                className="accent-primary"
              />
              <span>Attach Source Citations</span>
            </label>
          </div>
        </div>

        {error && (
          <div className="p-3 rounded-lg bg-red-500/10 border border-red-500/30 text-xs text-red-400">
            {error}
          </div>
        )}

        <button
          type="submit"
          disabled={submitting || (sourceTab === "file" ? !file : !url.trim())}
          className="bs-btn-primary px-6 py-3 text-sm inline-flex items-center gap-2"
        >
          <Sparkles className="w-4 h-4" />
          {submitting ? "Starting Pipeline..." : "Generate Summary"}
        </button>
      </form>
    </div>
  );
}
