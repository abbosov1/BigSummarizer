"use client";

import React, { useEffect, useState } from "react";
import { FolderKanban, Plus, Trash2 } from "lucide-react";
import { apiFetch } from "@/lib/api";

interface CollectionItem {
  id: string;
  name: string;
  description: string;
  document_count: number;
}

export default function CollectionsPage() {
  const [collections, setCollections] = useState<CollectionItem[]>([]);
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");

  const load = () => {
    apiFetch<CollectionItem[]>("/collections").then(setCollections);
  };

  useEffect(() => {
    load();
  }, []);

  const create = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!name.trim()) return;
    await apiFetch("/collections", {
      method: "POST",
      body: JSON.stringify({ name: name.trim(), description: description.trim() }),
    });
    setName("");
    setDescription("");
    load();
  };

  const remove = async (id: string) => {
    await apiFetch(`/collections/${id}`, { method: "DELETE" });
    load();
  };

  return (
    <div className="max-w-5xl mx-auto p-6 space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Collections</h1>
        <p className="text-sm text-muted">Group documents by research topic or project for multi-document analysis.</p>
      </div>

      <form onSubmit={create} className="bs-card p-5 grid sm:grid-cols-12 gap-3">
        <input
          value={name}
          onChange={(e) => setName(e.target.value)}
          placeholder="Collection name (e.g., University Research)"
          className="bs-input sm:col-span-4 text-sm"
          required
        />
        <input
          value={description}
          onChange={(e) => setDescription(e.target.value)}
          placeholder="Short description..."
          className="bs-input sm:col-span-6 text-sm"
        />
        <button type="submit" className="bs-btn-primary sm:col-span-2 text-xs inline-flex items-center justify-center gap-1.5 py-2.5">
          <Plus className="w-4 h-4" /> Create
        </button>
      </form>

      <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">
        {collections.map((c) => (
          <div key={c.id} className="bs-card p-5 space-y-3">
            <div className="flex items-start justify-between gap-2">
              <div className="flex items-center gap-2">
                <FolderKanban className="w-4 h-4 text-primary" />
                <h2 className="font-semibold text-sm">{c.name}</h2>
              </div>
              <button onClick={() => remove(c.id)} className="text-muted hover:text-red-400">
                <Trash2 className="w-4 h-4" />
              </button>
            </div>
            <p className="text-xs text-muted">{c.description || "No description"}</p>
            <p className="text-xs font-medium text-primary">{c.document_count} documents</p>
          </div>
        ))}
      </div>
    </div>
  );
}
