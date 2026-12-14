"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { FileText, Grid2X2, List, Search, Star, Trash2 } from "lucide-react";
import { apiFetch } from "@/lib/api";

interface DocItem {
  id: string;
  title: string;
  file_type: string;
  file_size_bytes: number;
  page_count: number;
  status: string;
  is_favorite: boolean;
  created_at: string;
  latest_summary_id: string | null;
}

export default function MyDocumentsPage() {
  const [docs, setDocs] = useState<DocItem[]>([]);
  const [view, setView] = useState<"grid" | "list">("grid");
  const [query, setQuery] = useState("");
  const [fileType, setFileType] = useState("");
  const [favOnly, setFavOnly] = useState(false);
  const [loading, setLoading] = useState(true);

  const load = useCallback(() => {
    setLoading(true);
    const params = new URLSearchParams();
    if (query.trim()) params.set("q", query.trim());
    if (fileType) params.set("file_type", fileType);
    if (favOnly) params.set("favorite", "true");
    apiFetch<DocItem[]>(`/documents?${params.toString()}`)
      .then(setDocs)
      .finally(() => setLoading(false));
  }, [query, fileType, favOnly]);

  useEffect(() => {
    load();
  }, [load]);

  const toggleFav = async (doc: DocItem) => {
    await apiFetch(`/documents/${doc.id}`, {
      method: "PATCH",
      body: JSON.stringify({ is_favorite: !doc.is_favorite }),
    });
    load();
  };

  const deleteDoc = async (docId: string) => {
    await apiFetch(`/documents/${docId}`, { method: "DELETE" });
    load();
  };

  return (
    <div className="max-w-7xl mx-auto p-6 space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold">My Documents</h1>
          <p className="text-sm text-muted">Search, filter, organize, and reopen summaries.</p>
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={() => setView("grid")}
            aria-label="Grid view"
            className={`p-2 rounded-lg border ${view === "grid" ? "border-primary text-primary" : "border-border text-muted"}`}
          >
            <Grid2X2 className="w-4 h-4" />
          </button>
          <button
            onClick={() => setView("list")}
            aria-label="List view"
            className={`p-2 rounded-lg border ${view === "list" ? "border-primary text-primary" : "border-border text-muted"}`}
          >
            <List className="w-4 h-4" />
          </button>
        </div>
      </div>

      {/* Filters */}
      <div className="flex flex-wrap gap-3">
        <div className="relative flex-1 min-w-[220px]">
          <Search className="w-4 h-4 absolute left-3 top-2.5 text-muted" />
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search documents..."
            className="bs-input pl-9 text-sm"
          />
        </div>
        <select
          value={fileType}
          onChange={(e) => setFileType(e.target.value)}
          className="bs-input !w-auto text-sm"
        >
          <option value="">All Formats</option>
          <option value="pdf">PDF</option>
          <option value="docx">DOCX</option>
          <option value="txt">TXT</option>
          <option value="md">Markdown</option>
          <option value="html">HTML</option>
        </select>
        <button
          onClick={() => setFavOnly(!favOnly)}
          className={`px-3.5 py-2 rounded-lg text-xs font-medium inline-flex items-center gap-1.5 border ${
            favOnly ? "border-warning text-warning bg-warning/10" : "border-border text-muted"
          }`}
        >
          <Star className="w-3.5 h-3.5" /> Favorites
        </button>
      </div>

      {loading ? (
        <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">
          {[1, 2, 3].map((i) => (
            <div key={i} className="h-36 bs-card animate-pulse" />
          ))}
        </div>
      ) : docs.length === 0 ? (
        <div className="bs-card p-10 text-center text-muted space-y-3">
          <FileText className="w-8 h-8 mx-auto opacity-50" />
          <p className="text-sm">No matching documents found.</p>
        </div>
      ) : view === "grid" ? (
        <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">
          {docs.map((doc) => (
            <div key={doc.id} className="bs-card p-5 flex flex-col justify-between gap-4">
              <div className="flex items-start justify-between gap-2">
                <div className="min-w-0">
                  <p className="font-semibold text-sm truncate">{doc.title}</p>
                  <p className="text-xs text-muted mt-1">
                    {doc.file_type.toUpperCase()} • {(doc.file_size_bytes / 1024).toFixed(1)} KB •{" "}
                    {doc.page_count} pages
                  </p>
                </div>
                <button onClick={() => toggleFav(doc)} aria-label="Favorite">
                  <Star
                    className={`w-4 h-4 ${doc.is_favorite ? "fill-warning text-warning" : "text-muted"}`}
                  />
                </button>
              </div>
              <div className="flex items-center justify-between pt-3 border-t border-border">
                {doc.latest_summary_id ? (
                  <Link
                    href={`/dashboard/workspace/${doc.latest_summary_id}`}
                    className="text-xs font-medium text-primary hover:underline"
                  >
                    Open Summary
                  </Link>
                ) : (
                  <span className="text-xs text-muted">{doc.status}</span>
                )}
                <button
                  onClick={() => deleteDoc(doc.id)}
                  aria-label="Delete document"
                  className="text-muted hover:text-red-400"
                >
                  <Trash2 className="w-4 h-4" />
                </button>
              </div>
            </div>
          ))}
        </div>
      ) : (
        <div className="bs-card divide-y divide-border">
          {docs.map((doc) => (
            <div key={doc.id} className="p-4 flex items-center justify-between gap-4">
              <div className="min-w-0">
                <p className="font-medium text-sm truncate">{doc.title}</p>
                <p className="text-xs text-muted">
                  {doc.file_type.toUpperCase()} • {doc.page_count} pages • {doc.status}
                </p>
              </div>
              <div className="flex items-center gap-3 shrink-0">
                <button onClick={() => toggleFav(doc)} aria-label="Favorite">
                  <Star
                    className={`w-4 h-4 ${doc.is_favorite ? "fill-warning text-warning" : "text-muted"}`}
                  />
                </button>
                {doc.latest_summary_id && (
                  <Link
                    href={`/dashboard/workspace/${doc.latest_summary_id}`}
                    className="bs-btn-secondary px-3 py-1.5 text-xs"
                  >
                    Open
                  </Link>
                )}
                <button onClick={() => deleteDoc(doc.id)} className="text-muted hover:text-red-400">
                  <Trash2 className="w-4 h-4" />
                </button>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
