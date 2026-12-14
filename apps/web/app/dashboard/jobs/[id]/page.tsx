"use client";

import React, { useEffect, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import { CheckCircle2, Circle, Loader2, XCircle } from "lucide-react";
import { apiFetch } from "@/lib/api";

const STAGE_LABELS: [string, string][] = [
  ["uploading", "Uploading document"],
  ["parsing", "Parsing content"],
  ["detecting_language", "Detecting language"],
  ["analyzing_structure", "Analyzing structure"],
  ["chunking", "Creating semantic chunks"],
  ["summarizing", "Generating summaries"],
  ["aggregating", "Aggregating results"],
  ["checking_facts", "Checking factual consistency"],
  ["finalizing", "Finalizing summary"],
];

interface JobState {
  id: string;
  status: string;
  current_stage: string;
  stages: Record<string, string>;
  summary_id: string | null;
  error_message: string | null;
}

export default function JobProcessingPage() {
  const params = useParams<{ id: string }>();
  const router = useRouter();
  const [job, setJob] = useState<JobState | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    const poll = async () => {
      try {
        const data = await apiFetch<JobState>(`/jobs/${params.id}`);
        if (!active) return;
        setJob(data);
        if (data.status === "completed" && data.summary_id) {
          router.replace(`/dashboard/workspace/${data.summary_id}`);
          return;
        }
        if (data.status === "pending" || data.status === "processing") {
          setTimeout(poll, 700);
        }
      } catch (err) {
        if (active) setError(err instanceof Error ? err.message : "Failed to load job status");
      }
    };
    poll();
    return () => {
      active = false;
    };
  }, [params.id, router]);

  return (
    <div className="max-w-2xl mx-auto p-6 space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Processing Document</h1>
        <p className="text-sm text-muted">
          Live pipeline status reported directly from the backend worker.
        </p>
      </div>

      <div className="bs-card p-6 space-y-3">
        {STAGE_LABELS.map(([key, label]) => {
          const st = job?.stages?.[key] || "pending";
          return (
            <div
              key={key}
              className="flex items-center justify-between py-2.5 px-3 rounded-lg bs-surface text-sm"
            >
              <div className="flex items-center gap-3">
                {st === "completed" ? (
                  <CheckCircle2 className="w-4 h-4 text-success" />
                ) : st === "processing" ? (
                  <Loader2 className="w-4 h-4 text-primary animate-spin" />
                ) : st === "failed" ? (
                  <XCircle className="w-4 h-4 text-red-400" />
                ) : (
                  <Circle className="w-4 h-4 text-muted opacity-50" />
                )}
                <span>{label}</span>
              </div>
              <span className="text-xs capitalize text-muted">{st}</span>
            </div>
          );
        })}
      </div>

      {(error || job?.error_message) && (
        <div className="p-4 rounded-lg bg-red-500/10 border border-red-500/30 text-sm text-red-400">
          {error || job?.error_message}
        </div>
      )}
    </div>
  );
}
