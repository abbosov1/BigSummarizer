"use client";

import React, { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import Link from "next/link";
import {
  Check,
  Copy,
  Download,
  FileText,
  MessageSquareText,
  Sparkles,
} from "lucide-react";
import { apiDownloadExport, apiFetch } from "@/lib/api";

interface Citation {
  chunk_index: number;
  section_title: string;
  page_start: number;
  page_end: number;
  excerpt: string;
}

interface SummaryData {
  id: string;
  document_id: string;
  document_title: string;
  mode: string;
  output_language: string;
  model_name: string;
  overall_summary: string;
  main_takeaways: string[];
  section_summaries: {
    section_index: number;
    section_title: string;
    page_start: number;
    page_end: number;
    summary_text: string;
    citations: Citation[];
  }[];
  citations: Citation[];
  fact_check: { consistency_score: number; verified_numbers: string[]; unverified_numbers: string[] };
}

interface DocDetail {
  pages: { page_number: number; text: string }[];
  sections: { section_index: number; title: string; page_start: number; page_end: number }[];
}

interface InsightsData {
  facts: { text: string; page_number: number }[];
  dates: { text: string; page_number: number }[];
  statistics: { text: string; page_number: number }[];
  quotes: { text: string; page_number: number }[];
  terminology: { text: string; page_number: number }[];
  entities: { name: string; mentions: number; pages: number[] }[];
}

export default function SummaryWorkspacePage() {
  const params = useParams<{ summaryId: string }>();
  const [summary, setSummary] = useState<SummaryData | null>(null);
  const [doc, setDoc] = useState<DocDetail | null>(null);
  const [insights, setInsights] = useState<InsightsData | null>(null);
  const [activePage, setActivePage] = useState<number>(1);
  const [mobileTab, setMobileTab] = useState<"outline" | "summary" | "insights">("summary");
  const [copied, setCopied] = useState(false);
  const [exporting, setExporting] = useState(false);

  useEffect(() => {
    apiFetch<SummaryData>(`/summaries/${params.summaryId}`).then((s) => {
      setSummary(s);
      apiFetch<DocDetail>(`/documents/${s.document_id}`).then(setDoc);
      apiFetch<InsightsData>(`/insights/${s.document_id}`).then(setInsights);
    });
  }, [params.summaryId]);

  const handleCopy = async () => {
    if (!summary) return;
    await navigator.clipboard.writeText(summary.overall_summary);
    setCopied(true);
    setTimeout(() => setCopied(false), 1800);
  };

  const handleExport = async (fmt: "pdf" | "docx" | "txt" | "md") => {
    if (!summary) return;
    setExporting(true);
    try {
      await apiDownloadExport(summary.id, fmt);
    } finally {
      setExporting(false);
    }
  };

  if (!summary) {
    return (
      <div className="p-6 space-y-4">
        <div className="h-10 w-64 rounded bg-border/50 animate-pulse" />
        <div className="grid lg:grid-cols-12 gap-4">
          <div className="lg:col-span-3 h-96 bs-card animate-pulse" />
          <div className="lg:col-span-6 h-96 bs-card animate-pulse" />
          <div className="lg:col-span-3 h-96 bs-card animate-pulse" />
        </div>
      </div>
    );
  }

  const currentPageObj = doc?.pages.find((p) => p.page_number === activePage) || doc?.pages[0];

  return (
    <div className="h-[calc(100vh-1rem)] flex flex-col">
      {/* Top Toolbar */}
      <div className="px-4 py-3 border-b border-border bs-surface flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3 min-w-0">
          <FileText className="w-5 h-5 text-primary shrink-0" />
          <div className="min-w-0">
            <h1 className="font-semibold text-sm truncate">{summary.document_title}</h1>
            <p className="text-[11px] text-muted">
              Mode: {summary.mode} • Language: {summary.output_language.toUpperCase()} • Consistency:{" "}
              {Math.round((summary.fact_check?.consistency_score ?? 1) * 100)}%
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button onClick={handleCopy} className="bs-btn-secondary px-3 py-1.5 text-xs inline-flex items-center gap-1.5">
            {copied ? <Check className="w-3.5 h-3.5 text-success" /> : <Copy className="w-3.5 h-3.5" />}
            {copied ? "Copied" : "Copy"}
          </button>
          {(["pdf", "docx", "md", "txt"] as const).map((fmt) => (
            <button
              key={fmt}
              disabled={exporting}
              onClick={() => handleExport(fmt)}
              className="bs-btn-secondary px-2.5 py-1.5 text-xs inline-flex items-center gap-1 uppercase"
            >
              <Download className="w-3 h-3" /> {fmt}
            </button>
          ))}
          <Link
            href={`/dashboard/assistant?doc=${summary.document_id}`}
            className="bs-btn-primary px-3 py-1.5 text-xs inline-flex items-center gap-1.5"
          >
            <MessageSquareText className="w-3.5 h-3.5" /> Ask AI
          </Link>
        </div>
      </div>

      {/* Mobile Tab Switcher */}
      <div className="lg:hidden flex border-b border-border bs-surface text-xs">
        {(["outline", "summary", "insights"] as const).map((tab) => (
          <button
            key={tab}
            onClick={() => setMobileTab(tab)}
            className={`flex-1 py-2.5 font-medium capitalize ${
              mobileTab === tab ? "text-primary border-b-2 border-primary" : "text-muted"
            }`}
          >
            {tab}
          </button>
        ))}
      </div>

      {/* 3-Panel Desktop Workspace */}
      <div className="flex-1 min-h-0 grid lg:grid-cols-12">
        {/* Left Panel: Outline & Original Viewer */}
        <section
          className={`lg:col-span-3 border-r border-border overflow-y-auto p-4 space-y-4 ${
            mobileTab === "outline" ? "block" : "hidden lg:block"
          }`}
        >
          <div>
            <p className="text-[11px] font-semibold uppercase tracking-wider text-muted mb-2">
              Document Outline
            </p>
            <div className="space-y-1">
              {doc?.sections.map((sec) => (
                <button
                  key={sec.section_index}
                  onClick={() => setActivePage(sec.page_start)}
                  className="w-full text-left px-2.5 py-1.5 rounded-md text-xs hover:bg-card flex justify-between gap-2"
                >
                  <span className="truncate">{sec.title}</span>
                  <span className="text-muted shrink-0">p.{sec.page_start}</span>
                </button>
              ))}
            </div>
          </div>

          <div className="pt-3 border-t border-border">
            <div className="flex items-center justify-between mb-2">
              <p className="text-[11px] font-semibold uppercase tracking-wider text-muted">
                Source Viewer
              </p>
              <span className="text-[11px] text-primary font-medium">Page {activePage}</span>
            </div>
            <div className="bs-card p-3 font-serif text-xs leading-relaxed text-muted whitespace-pre-wrap max-h-96 overflow-y-auto">
              {currentPageObj?.text || "No text on this page."}
            </div>
          </div>
        </section>

        {/* Center Panel: Summary & Clickable Citations */}
        <section
          className={`lg:col-span-6 border-r border-border overflow-y-auto p-6 space-y-6 ${
            mobileTab === "summary" ? "block" : "hidden lg:block"
          }`}
        >
          <div className="bs-card p-5 space-y-3">
            <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-primary">
              <Sparkles className="w-3.5 h-3.5" /> Overall Summary
            </div>
            <p className="text-sm leading-relaxed whitespace-pre-line">{summary.overall_summary}</p>
          </div>

          {summary.main_takeaways.length > 0 && (
            <div className="bs-card p-5 space-y-3">
              <h2 className="text-xs font-semibold uppercase tracking-wider text-muted">
                Main Takeaways
              </h2>
              <ul className="space-y-2 text-sm">
                {summary.main_takeaways.map((t, idx) => (
                  <li key={idx} className="flex gap-2">
                    <span className="text-primary font-bold">•</span>
                    <span>{t}</span>
                  </li>
                ))}
              </ul>
            </div>
          )}

          <div className="space-y-3">
            <h2 className="text-xs font-semibold uppercase tracking-wider text-muted">
              Section-by-Section Summary
            </h2>
            {summary.section_summaries.map((sec) => (
              <div key={sec.section_index} className="bs-card p-4 space-y-2">
                <div className="flex items-center justify-between gap-2">
                  <h3 className="font-semibold text-sm">{sec.section_title}</h3>
                  <button
                    onClick={() => {
                      setActivePage(sec.page_start);
                      setMobileTab("outline");
                    }}
                    className="px-2 py-0.5 rounded text-[11px] bg-primary/15 text-primary hover:bg-primary/25"
                  >
                    Source p.{sec.page_start}
                    {sec.page_end !== sec.page_start ? `–${sec.page_end}` : ""}
                  </button>
                </div>
                <p className="text-sm text-muted leading-relaxed">{sec.summary_text}</p>
              </div>
            ))}
          </div>
        </section>

        {/* Right Panel: Intelligence & Insights */}
        <section
          className={`lg:col-span-3 overflow-y-auto p-4 space-y-4 ${
            mobileTab === "insights" ? "block" : "hidden lg:block"
          }`}
        >
          <p className="text-[11px] font-semibold uppercase tracking-wider text-muted">
            Intelligence &amp; Insights
          </p>

          {insights && (
            <>
              {insights.statistics.length > 0 && (
                <div className="bs-card p-3.5 space-y-2">
                  <p className="text-xs font-semibold">Key Statistics</p>
                  <div className="flex flex-wrap gap-1.5">
                    {insights.statistics.map((st, idx) => (
                      <button
                        key={idx}
                        onClick={() => setActivePage(st.page_number)}
                        className="px-2 py-0.5 rounded text-xs bg-primary/15 text-primary"
                      >
                        {st.text} (p.{st.page_number})
                      </button>
                    ))}
                  </div>
                </div>
              )}

              {insights.entities.length > 0 && (
                <div className="bs-card p-3.5 space-y-2">
                  <p className="text-xs font-semibold">Named Entities</p>
                  <div className="space-y-1.5">
                    {insights.entities.slice(0, 8).map((ent, idx) => (
                      <div key={idx} className="flex items-center justify-between text-xs">
                        <span className="truncate">{ent.name}</span>
                        <span className="text-muted shrink-0">{ent.mentions}×</span>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {insights.dates.length > 0 && (
                <div className="bs-card p-3.5 space-y-2">
                  <p className="text-xs font-semibold">Important Dates</p>
                  <div className="flex flex-wrap gap-1.5">
                    {insights.dates.map((d, idx) => (
                      <button
                        key={idx}
                        onClick={() => setActivePage(d.page_number)}
                        className="px-2 py-0.5 rounded text-xs bs-surface text-muted"
                      >
                        {d.text}
                      </button>
                    ))}
                  </div>
                </div>
              )}

              {insights.quotes.length > 0 && (
                <div className="bs-card p-3.5 space-y-2">
                  <p className="text-xs font-semibold">Notable Quotes</p>
                  {insights.quotes.slice(0, 4).map((q, idx) => (
                    <blockquote
                      key={idx}
                      onClick={() => setActivePage(q.page_number)}
                      className="text-xs font-serif italic text-muted border-l-2 border-primary pl-2.5 cursor-pointer"
                    >
                      &ldquo;{q.text}&rdquo; <span className="not-italic text-primary">p.{q.page_number}</span>
                    </blockquote>
                  ))}
                </div>
              )}
            </>
          )}
        </section>
      </div>
    </div>
  );
}
