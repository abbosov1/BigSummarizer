"use client";

import React, { useState } from "react";
import Link from "next/link";
import {
  ArrowRight,
  BookOpen,
  CheckCircle2,
  FileSearch,
  FileText,
  Globe,
  Layers,
  Lock,
  MessageSquareText,
  Moon,
  ShieldCheck,
  Sparkles,
  Sun,
} from "lucide-react";
import { API_BASE } from "@/lib/api";
import { useTheme } from "@/components/ThemeProvider";

const SAMPLE_TEXT = `In 2025, Meridian Energy Institute published a 180-page review evaluating utility-scale solar and lithium-iron-phosphate battery storage across 14 European regional grids. Utility-scale solar electricity costs declined by 72% over the decade, while LFP battery installations grew by 140% in 2024 alone. A primary operational challenge remains evening peak intermittency between 18:00 and 22:00. The report concludes that combining four-hour modular storage with automated grid forecasting reduces curtailment by 38% and saves operators $420 million annually.`;

interface DemoResult {
  overall_summary: string;
  main_takeaways: string[];
  detected_language: string;
  fact_check: { consistency_score: number };
  insights?: { statistics: { text: string }[]; dates: { text: string }[] };
}

export default function LandingPage() {
  const { theme, toggleTheme } = useTheme();
  const [demoText, setDemoText] = useState(SAMPLE_TEXT);
  const [demoMode, setDemoMode] = useState("executive");
  const [demoLoading, setDemoLoading] = useState(false);
  const [demoError, setDemoError] = useState<string | null>(null);
  const [demoResult, setDemoResult] = useState<DemoResult | null>(null);

  const runDemo = async () => {
    setDemoLoading(true);
    setDemoError(null);
    try {
      const res = await fetch(`${API_BASE}/demo/summarize`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text: demoText, mode: demoMode, length: "short" }),
      });
      if (!res.ok) {
        const err = await res.json().catch(() => ({}));
        throw new Error(err.detail || "Demo service unavailable");
      }
      setDemoResult(await res.json());
    } catch (e) {
      setDemoError(e instanceof Error ? e.message : "Failed to summarize");
    } finally {
      setDemoLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-bg">
      {/* Navbar */}
      <header className="sticky top-0 z-50 backdrop-blur-md bg-bg/85 border-b border-border">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 h-16 flex items-center justify-between">
          <Link href="/" className="flex items-center gap-2.5">
            <div className="w-8 h-8 rounded-lg bg-primary/15 border border-primary/40 flex items-center justify-center text-primary">
              <Sparkles className="w-4 h-4" />
            </div>
            <span className="font-semibold text-base tracking-tight">BigSummarizer</span>
          </Link>

          <nav className="hidden md:flex items-center gap-6 text-sm text-muted">
            <a href="#demo" className="hover:text-[var(--text-primary)]">Product</a>
            <a href="#features" className="hover:text-[var(--text-primary)]">Features</a>
            <a href="#how-it-works" className="hover:text-[var(--text-primary)]">How it works</a>
            <a href="#technology" className="hover:text-[var(--text-primary)]">Technology</a>
            <a href="#faq" className="hover:text-[var(--text-primary)]">FAQ</a>
          </nav>

          <div className="flex items-center gap-2.5">
            <button
              onClick={toggleTheme}
              aria-label="Toggle theme"
              className="p-2 rounded-lg border border-border hover:border-primary text-muted"
            >
              {theme === "dark" ? <Sun className="w-4 h-4" /> : <Moon className="w-4 h-4" />}
            </button>
            <Link href="/login" className="px-3.5 py-2 text-sm text-muted hover:text-[var(--text-primary)]">
              Sign In
            </Link>
            <Link href="/register" className="bs-btn-primary px-4 py-2 text-sm">
              Get Started
            </Link>
          </div>
        </div>
      </header>

      {/* Hero Section */}
      <section className="max-w-7xl mx-auto px-4 sm:px-6 pt-16 pb-20">
        <div className="grid lg:grid-cols-12 gap-10 items-center">
          <div className="lg:col-span-6 space-y-6">
            <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full text-xs font-medium bg-primary/10 text-primary border border-primary/25">
              <span>100% Open-Source</span>
              <span>•</span>
              <span>$0 Mandatory Services</span>
              <span>•</span>
              <span>Offline-Capable</span>
            </div>

            <h1 className="text-4xl sm:text-5xl font-bold tracking-tight leading-tight">
              Understand More.{" "}
              <span className="text-primary">Read Less.</span>
            </h1>

            <p className="text-lg text-muted leading-relaxed">
              Turn hundreds of pages into clear, intelligent summaries without losing the
              information that matters. Source-grounded citations, key insights extraction,
              multilingual intelligence, and private RAG Q&amp;A.
            </p>

            <div className="flex flex-wrap gap-3 pt-2">
              <Link
                href="/register"
                className="bs-btn-primary px-6 py-3 text-sm inline-flex items-center gap-2"
              >
                Start Summarizing <ArrowRight className="w-4 h-4" />
              </Link>
              <a href="#features" className="bs-btn-secondary px-6 py-3 text-sm">
                Explore Features
              </a>
            </div>
          </div>

          {/* Product Preview */}
          <div className="lg:col-span-6">
            <div className="bs-card p-4 shadow-sm">
              <div className="flex items-center justify-between border-b border-border pb-3 mb-4 text-xs text-muted">
                <span className="font-medium text-[var(--text-primary)]">
                  Workspace — Climate_Grid_2025.pdf (180 pages)
                </span>
                <span className="px-2 py-0.5 rounded bg-success/15 text-success font-medium">
                  100% Grounded
                </span>
              </div>
              <div className="grid sm:grid-cols-2 gap-4 text-xs">
                <div className="bs-surface rounded-lg p-3 space-y-2">
                  <p className="font-semibold text-[11px] uppercase tracking-wider text-muted">
                    Source Document
                  </p>
                  <p className="font-serif text-sm leading-relaxed text-muted">
                    &ldquo;Utility-scale solar electricity costs declined by{" "}
                    <mark className="bg-primary/25 text-[var(--text-primary)] px-1 rounded">
                      72% over the decade
                    </mark>
                    , while LFP battery installations grew by 140% in 2024...&rdquo;
                  </p>
                  <span className="inline-block text-[11px] text-primary">Page 42 • Section 3.2</span>
                </div>
                <div className="bs-surface rounded-lg p-3 space-y-2.5">
                  <p className="font-semibold text-[11px] uppercase tracking-wider text-muted">
                    AI Summary &amp; Insights
                  </p>
                  <ul className="space-y-1.5 text-muted">
                    <li className="flex gap-1.5">
                      <CheckCircle2 className="w-3.5 h-3.5 text-success shrink-0 mt-0.5" />
                      <span>Solar costs fell 72%; LFP storage grew 140% [p.42]</span>
                    </li>
                    <li className="flex gap-1.5">
                      <CheckCircle2 className="w-3.5 h-3.5 text-success shrink-0 mt-0.5" />
                      <span>4-hour storage cuts curtailment by 38% [p.87]</span>
                    </li>
                  </ul>
                  <div className="flex flex-wrap gap-1.5 pt-1">
                    <span className="px-2 py-0.5 rounded bg-primary/15 text-primary">$420M/yr</span>
                    <span className="px-2 py-0.5 rounded bg-secondary/15 text-secondary">14 Grids</span>
                    <span className="px-2 py-0.5 rounded bg-success/15 text-success">EN • UZ • RU</span>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Interactive Demo */}
      <section id="demo" className="max-w-7xl mx-auto px-4 sm:px-6 py-16 border-t border-border">
        <div className="mb-8">
          <h2 className="text-2xl font-bold">Interactive Live Demo</h2>
          <p className="text-muted text-sm mt-1">
            Test the real local hierarchical summarization engine right now.
          </p>
        </div>

        <div className="grid lg:grid-cols-2 gap-6">
          <div className="bs-card p-5 space-y-4">
            <div className="flex items-center justify-between gap-3">
              <label className="text-sm font-medium">Sample Document Text</label>
              <select
                value={demoMode}
                onChange={(e) => setDemoMode(e.target.value)}
                className="bs-input !w-auto text-xs"
              >
                <option value="quick">Quick Summary</option>
                <option value="standard">Standard Summary</option>
                <option value="executive">Executive Summary</option>
                <option value="bullet_points">Bullet Points</option>
                <option value="extractive">Extractive</option>
              </select>
            </div>
            <textarea
              rows={7}
              value={demoText}
              onChange={(e) => setDemoText(e.target.value)}
              className="bs-input font-serif text-sm leading-relaxed"
            />
            <button
              onClick={runDemo}
              disabled={demoLoading || demoText.trim().length < 40}
              className="bs-btn-primary px-5 py-2.5 text-sm inline-flex items-center gap-2"
            >
              <Sparkles className="w-4 h-4" />
              {demoLoading ? "Analyzing..." : "Generate Live Summary"}
            </button>
            {demoError && <p className="text-xs text-red-400">{demoError}</p>}
          </div>

          <div className="bs-card p-5 flex flex-col justify-between">
            {demoResult ? (
              <div className="space-y-4">
                <div className="flex items-center justify-between text-xs">
                  <span className="font-semibold uppercase tracking-wider text-primary">
                    Summary Output
                  </span>
                  <span className="text-success">
                    Consistency: {Math.round(demoResult.fact_check.consistency_score * 100)}% • Lang:{" "}
                    {demoResult.detected_language.toUpperCase()}
                  </span>
                </div>
                <p className="text-sm leading-relaxed whitespace-pre-line">
                  {demoResult.overall_summary}
                </p>
                {demoResult.insights?.statistics && demoResult.insights.statistics.length > 0 && (
                  <div className="pt-3 border-t border-border">
                    <p className="text-xs font-medium text-muted mb-2">Extracted Statistics</p>
                    <div className="flex flex-wrap gap-1.5">
                      {demoResult.insights.statistics.slice(0, 6).map((st, idx) => (
                        <span
                          key={idx}
                          className="px-2 py-0.5 text-xs rounded bg-primary/15 text-primary"
                        >
                          {st.text}
                        </span>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            ) : (
              <div className="h-full flex flex-col items-center justify-center text-center py-10 text-muted">
                <FileSearch className="w-8 h-8 mb-3 opacity-60" />
                <p className="text-sm">Click &ldquo;Generate Live Summary&rdquo; to inspect real output.</p>
              </div>
            )}
          </div>
        </div>
      </section>

      {/* Features */}
      <section id="features" className="max-w-7xl mx-auto px-4 sm:px-6 py-16 border-t border-border">
        <h2 className="text-2xl font-bold mb-8">Core Capabilities</h2>
        <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-5">
          {[
            {
              icon: Layers,
              title: "Hierarchical Summarization",
              desc: "Process 500-page PDFs cleanly with section-aware chunking, 8 summary modes, and factual checks.",
            },
            {
              icon: Globe,
              title: "Multilingual Intelligence",
              desc: "Automatic detection and processing for English, Uzbek, and Russian documents.",
            },
            {
              icon: FileSearch,
              title: "Key Insights Extraction",
              desc: "Automatically pull statistics, dates, named entities, quotes, and problem-solution pairs.",
            },
            {
              icon: MessageSquareText,
              title: "Grounded AI Assistant (RAG)",
              desc: "Ask questions about your documents with page-level citations and prompt-injection protection.",
            },
            {
              icon: BookOpen,
              title: "Multi-Document Analysis",
              desc: "Compare multiple reports side-by-side to spot agreements, contradictions, and overlaps.",
            },
            {
              icon: FileText,
              title: "Export Center",
              desc: "Download structured summaries with citations in PDF, DOCX, TXT, and Markdown formats.",
            },
          ].map((f) => {
            const Icon = f.icon;
            return (
              <div key={f.title} className="bs-card p-5 space-y-3">
                <div className="w-9 h-9 rounded-lg bg-primary/15 text-primary flex items-center justify-center">
                  <Icon className="w-4 h-4" />
                </div>
                <h3 className="font-semibold text-base">{f.title}</h3>
                <p className="text-sm text-muted leading-relaxed">{f.desc}</p>
              </div>
            );
          })}
        </div>
      </section>

      {/* How It Works */}
      <section id="how-it-works" className="max-w-7xl mx-auto px-4 sm:px-6 py-16 border-t border-border">
        <h2 className="text-2xl font-bold mb-8">How It Works</h2>
        <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-5">
          {[
            ["01", "Upload or Import", "Drop PDF, DOCX, TXT, MD, HTML files or paste a verified article URL."],
            ["02", "Parse & Chunk", "Structure detection splits pages into semantic chunks with exact offsets."],
            ["03", "Hierarchical AI", "Local open-weight models summarize, aggregate, and verify numbers."],
            ["04", "Explore & Chat", "Review citations in the 3-panel workspace, ask RAG questions, or export."],
          ].map(([step, title, desc]) => (
            <div key={step} className="bs-card p-5 space-y-2">
              <span className="text-xs font-mono text-primary">{step}</span>
              <h3 className="font-semibold">{title}</h3>
              <p className="text-sm text-muted">{desc}</p>
            </div>
          ))}
        </div>
      </section>

      {/* Technology & Privacy */}
      <section id="technology" className="max-w-7xl mx-auto px-4 sm:px-6 py-16 border-t border-border">
        <div className="grid md:grid-cols-2 gap-6">
          <div className="bs-card p-6 space-y-4">
            <div className="flex items-center gap-2 text-primary font-semibold">
              <ShieldCheck className="w-5 h-5" /> 100% Open-Source Stack
            </div>
            <p className="text-sm text-muted">
              Built exclusively on self-hostable open-source technologies with zero mandatory paid APIs:
            </p>
            <div className="flex flex-wrap gap-2 text-xs">
              {["Next.js", "TypeScript", "FastAPI", "PostgreSQL", "pgvector", "Valkey", "PyTorch", "Transformers", "PEFT/LoRA", "Docker", "Caddy"].map(
                (tech) => (
                  <span key={tech} className="px-2.5 py-1 rounded-md bs-surface">
                    {tech}
                  </span>
                )
              )}
            </div>
          </div>

          <div className="bs-card p-6 space-y-4">
            <div className="flex items-center gap-2 text-success font-semibold">
              <Lock className="w-5 h-5" /> Privacy &amp; Security by Design
            </div>
            <ul className="space-y-2 text-sm text-muted">
              <li>• Argon2id password hashing &amp; strict user-level data isolation</li>
              <li>• Private local storage with magic-byte upload verification</li>
              <li>• SSRF-protected URL fetching &amp; RAG prompt-injection defenses</li>
              <li>• Full offline operation after models are cached locally</li>
            </ul>
          </div>
        </div>
      </section>

      {/* FAQ */}
      <section id="faq" className="max-w-7xl mx-auto px-4 sm:px-6 py-16 border-t border-border">
        <h2 className="text-2xl font-bold mb-6">Frequently Asked Questions</h2>
        <div className="grid md:grid-cols-2 gap-4">
          {[
            [
              "Does BigSummarizer require paid OpenAI/Anthropic keys?",
              "No. Every summarization, embedding, and RAG workflow runs locally using open-weight models.",
            ],
            [
              "Which document formats are supported?",
              "PDF, DOCX, TXT, Markdown (.md), HTML, and SSRF-validated web article URLs.",
            ],
            [
              "Can it summarize Uzbek and Russian documents?",
              "Yes. English, Uzbek, and Russian are supported with automatic language detection.",
            ],
            [
              "Can I delete all my documents and account?",
              "Yes. Settings includes one-click full deletion of your account, database records, and stored files.",
            ],
          ].map(([q, a]) => (
            <div key={q} className="bs-card p-5 space-y-2">
              <h3 className="font-semibold text-sm">{q}</h3>
              <p className="text-sm text-muted">{a}</p>
            </div>
          ))}
        </div>
      </section>

      {/* Footer */}
      <footer className="border-t border-border py-8 text-center text-xs text-muted">
        BigSummarizer • Open-Source AI Document Intelligence Platform • Apache-2.0 License
      </footer>
    </div>
  );
}
