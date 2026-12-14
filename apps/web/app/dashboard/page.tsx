"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import {
  Activity,
  BookOpen,
  FileText,
  FolderKanban,
  PlusCircle,
  Sparkles,
} from "lucide-react";
import { apiFetch } from "@/lib/api";

interface Stats {
  total_documents: number;
  summaries_created: number;
  pages_processed: number;
  active_jobs: number;
}

interface DocItem {
  id: string;
  title: string;
  file_type: string;
  page_count: number;
  status: string;
  created_at: string;
  latest_summary_id: string | null;
}

interface JobItem {
  id: string;
  status: string;
  current_stage: string;
  summary_id: string | null;
  created_at: string;
}

export default function DashboardOverviewPage() {
  const [stats, setStats] = useState<Stats | null>(null);
  const [docs, setDocs] = useState<DocItem[]>([]);
  const [jobs, setJobs] = useState<JobItem[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    Promise.all([
      apiFetch<Stats>("/dashboard/stats"),
      apiFetch<DocItem[]>("/documents"),
      apiFetch<JobItem[]>("/jobs"),
    ])
      .then(([s, d, j]) => {
        setStats(s);
        setDocs(d.slice(0, 6));
        setJobs(j.slice(0, 5));
      })
      .finally(() => setLoading(false));
  }, []);

  return (
    <div className="max-w-7xl mx-auto p-6 space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold">Overview</h1>
          <p className="text-sm text-muted">Real-time summary of your private Document Intelligence workspace.</p>
        </div>
        <Link href="/dashboard/new" className="bs-btn-primary px-4 py-2.5 text-sm inline-flex items-center gap-2">
          <PlusCircle className="w-4 h-4" /> New Summary
        </Link>
      </div>

      {/* Real Backend Stats */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        {[
          { label: "Total Documents", value: stats?.total_documents ?? 0, icon: FileText, color: "text-primary" },
          { label: "Summaries Created", value: stats?.summaries_created ?? 0, icon: Sparkles, color: "text-secondary" },
          { label: "Pages Processed", value: stats?.pages_processed ?? 0, icon: BookOpen, color: "text-success" },
          { label: "Active Jobs", value: stats?.active_jobs ?? 0, icon: Activity, color: "text-warning" },
        ].map((card) => {
          const Icon = card.icon;
          return (
            <div key={card.label} className="bs-card p-5 space-y-2">
              <div className="flex items-center justify-between">
                <span className="text-xs font-medium text-muted">{card.label}</span>
                <Icon className={`w-4 h-4 ${card.color}`} />
              </div>
              {loading ? (
                <div className="h-8 w-16 rounded bg-border/50 animate-pulse" />
              ) : (
                <p className="text-2xl font-bold">{card.value}</p>
              )}
            </div>
          );
        })}
      </div>

      <div className="grid lg:grid-cols-12 gap-6">
        {/* Recent Documents */}
        <div className="lg:col-span-7 bs-card p-5 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="font-semibold text-base">Recent Documents</h2>
            <Link href="/dashboard/documents" className="text-xs text-primary hover:underline">
              View all
            </Link>
          </div>
          {loading ? (
            <div className="space-y-3">
              {[1, 2, 3].map((i) => (
                <div key={i} className="h-12 rounded-lg bg-border/40 animate-pulse" />
              ))}
            </div>
          ) : docs.length === 0 ? (
            <div className="text-center py-10 text-muted space-y-3">
              <FolderKanban className="w-8 h-8 mx-auto opacity-50" />
              <p className="text-sm">No documents uploaded yet.</p>
              <Link href="/dashboard/new" className="bs-btn-primary px-4 py-2 text-xs inline-block">
                Upload your first document
              </Link>
            </div>
          ) : (
            <div className="divide-y divide-border">
              {docs.map((doc) => (
                <div key={doc.id} className="py-3 flex items-center justify-between gap-3">
                  <div className="min-w-0">
                    <p className="text-sm font-medium truncate">{doc.title}</p>
                    <p className="text-xs text-muted">
                      {doc.file_type.toUpperCase()} • {doc.page_count} pages • {doc.status}
                    </p>
                  </div>
                  {doc.latest_summary_id ? (
                    <Link
                      href={`/dashboard/workspace/${doc.latest_summary_id}`}
                      className="bs-btn-secondary px-3 py-1.5 text-xs shrink-0"
                    >
                      Open Workspace
                    </Link>
                  ) : (
                    <span className="text-xs text-muted">{doc.status}</span>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Processing Jobs */}
        <div className="lg:col-span-5 bs-card p-5 space-y-4">
          <h2 className="font-semibold text-base">Processing Jobs</h2>
          {loading ? (
            <div className="space-y-3">
              {[1, 2].map((i) => (
                <div key={i} className="h-12 rounded-lg bg-border/40 animate-pulse" />
              ))}
            </div>
          ) : jobs.length === 0 ? (
            <p className="text-sm text-muted py-6 text-center">No background jobs yet.</p>
          ) : (
            <div className="space-y-2.5">
              {jobs.map((job) => (
                <Link
                  key={job.id}
                  href={job.summary_id ? `/dashboard/workspace/${job.summary_id}` : `/dashboard/jobs/${job.id}`}
                  className="block p-3 rounded-lg bs-surface hover:border-primary transition-colors"
                >
                  <div className="flex items-center justify-between text-xs">
                    <span className="font-medium capitalize">{job.current_stage.replaceAll("_", " ")}</span>
                    <span
                      className={`px-2 py-0.5 rounded font-medium ${
                        job.status === "completed"
                          ? "bg-success/15 text-success"
                          : job.status === "failed"
                            ? "bg-red-500/15 text-red-400"
                            : "bg-warning/15 text-warning"
                      }`}
                    >
                      {job.status}
                    </span>
                  </div>
                  <p className="text-[11px] text-muted mt-1 font-mono">{job.id.slice(0, 12)}...</p>
                </Link>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
