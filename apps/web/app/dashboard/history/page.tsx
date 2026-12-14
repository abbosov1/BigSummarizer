"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { History } from "lucide-react";
import { apiFetch } from "@/lib/api";

interface HistoryItem {
  summary_id: string;
  document_title: string;
  mode: string;
  output_language: string;
  model_name: string;
  preview: string;
  created_at: string;
}

export default function HistoryPage() {
  const [items, setItems] = useState<HistoryItem[]>([]);

  useEffect(() => {
    apiFetch<HistoryItem[]>("/history").then(setItems);
  }, []);

  return (
    <div className="max-w-5xl mx-auto p-6 space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Summary History</h1>
        <p className="text-sm text-muted">Reopen any previously generated summary and its source citations.</p>
      </div>

      {items.length === 0 ? (
        <div className="bs-card p-10 text-center text-muted space-y-2">
          <History className="w-8 h-8 mx-auto opacity-50" />
          <p className="text-sm">No summary history yet.</p>
        </div>
      ) : (
        <div className="space-y-3">
          {items.map((h) => (
            <Link
              key={h.summary_id}
              href={`/dashboard/workspace/${h.summary_id}`}
              className="block bs-card p-5 hover:border-primary transition-colors space-y-2"
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h2 className="font-semibold text-sm">{h.document_title}</h2>
                <span className="text-xs text-primary">
                  {h.mode} • {h.output_language.toUpperCase()}
                </span>
              </div>
              <p className="text-xs text-muted line-clamp-2">{h.preview}</p>
            </Link>
          ))}
        </div>
      )}
    </div>
  );
}
