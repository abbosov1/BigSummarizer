"use client";

import React, { useEffect, useState } from "react";
import { GitCompareArrows, MessageSquareText, Send } from "lucide-react";
import { apiFetch } from "@/lib/api";

interface DocItem {
  id: string;
  title: string;
  page_count: number;
}

interface ChatSource {
  document_id: string;
  document_title: string;
  section_title: string;
  page_start: number;
  excerpt: string;
  score: number;
}

interface ChatMsg {
  role: "user" | "assistant";
  content: string;
  sources?: ChatSource[];
}

interface CompareResult {
  documents: { id: string; title: string }[];
  common_themes: string[];
  differences: string[];
  potential_contradictions: string[];
  combined_summary: string;
}

export default function AssistantPage() {
  const [docs, setDocs] = useState<DocItem[]>([]);
  const [selectedIds, setSelectedIds] = useState<string[]>([]);
  const [messages, setMessages] = useState<ChatMsg[]>([]);
  const [question, setQuestion] = useState("");
  const [conversationId, setConversationId] = useState<string | null>(null);
  const [sending, setSending] = useState(false);
  const [compareResult, setCompareResult] = useState<CompareResult | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    apiFetch<DocItem[]>("/documents").then((list) => {
      setDocs(list);
      if (list.length > 0) setSelectedIds([list[0].id]);
    });
  }, []);

  const toggleDoc = (id: string) => {
    setSelectedIds((prev) =>
      prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]
    );
  };

  const sendQuestion = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!question.trim() || selectedIds.length === 0) return;
    const q = question.trim();
    setMessages((prev) => [...prev, { role: "user", content: q }]);
    setQuestion("");
    setSending(true);
    setError(null);
    try {
      const res = await apiFetch<{
        conversation_id: string;
        answer: string;
        sources: ChatSource[];
      }>("/assistant/chat", {
        method: "POST",
        body: JSON.stringify({
          document_ids: selectedIds,
          question: q,
          conversation_id: conversationId,
        }),
      });
      setConversationId(res.conversation_id);
      setMessages((prev) => [
        ...prev,
        { role: "assistant", content: res.answer, sources: res.sources },
      ]);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Assistant request failed");
    } finally {
      setSending(false);
    }
  };

  const runCompare = async () => {
    if (selectedIds.length < 2) return;
    setError(null);
    try {
      const res = await apiFetch<CompareResult>("/documents/compare", {
        method: "POST",
        body: JSON.stringify({ document_ids: selectedIds }),
      });
      setCompareResult(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Comparison failed");
    }
  };

  return (
    <div className="max-w-7xl mx-auto p-6 grid lg:grid-cols-12 gap-6">
      {/* Chat Panel */}
      <div className="lg:col-span-8 bs-card flex flex-col h-[calc(100vh-6rem)]">
        <div className="p-4 border-b border-border flex items-center justify-between">
          <div className="flex items-center gap-2">
            <MessageSquareText className="w-5 h-5 text-primary" />
            <div>
              <h1 className="font-semibold text-sm">Grounded AI Document Assistant</h1>
              <p className="text-[11px] text-muted">
                Answers strictly from selected documents with page citations.
              </p>
            </div>
          </div>
          {selectedIds.length >= 2 && (
            <button
              onClick={runCompare}
              className="bs-btn-secondary px-3 py-1.5 text-xs inline-flex items-center gap-1.5"
            >
              <GitCompareArrows className="w-3.5 h-3.5 text-primary" /> Compare ({selectedIds.length})
            </button>
          )}
        </div>

        <div className="flex-1 overflow-y-auto p-4 space-y-4">
          {messages.length === 0 && !compareResult && (
            <div className="text-center py-12 text-muted space-y-3">
              <p className="text-sm">Ask any question about your selected documents.</p>
              <div className="flex flex-wrap justify-center gap-2">
                {[
                  "What is the main objective of this document?",
                  "Which key statistics or metrics are reported?",
                  "What are the main challenges and solutions?",
                ].map((prompt) => (
                  <button
                    key={prompt}
                    onClick={() => setQuestion(prompt)}
                    className="bs-surface px-3 py-1.5 rounded-lg text-xs hover:border-primary"
                  >
                    {prompt}
                  </button>
                ))}
              </div>
            </div>
          )}

          {compareResult && (
            <div className="bs-surface rounded-lg p-4 space-y-3 text-xs">
              <p className="font-semibold text-primary">Multi-Document Comparison</p>
              <p className="leading-relaxed">{compareResult.combined_summary}</p>
              {compareResult.common_themes.length > 0 && (
                <div>
                  <span className="font-semibold">Common Themes: </span>
                  <span className="text-muted">{compareResult.common_themes.join(", ")}</span>
                </div>
              )}
              {compareResult.potential_contradictions.length > 0 && (
                <div>
                  <span className="font-semibold text-warning">Potential Contradictions: </span>
                  <span className="text-muted">
                    {compareResult.potential_contradictions.join(" | ")}
                  </span>
                </div>
              )}
            </div>
          )}

          {messages.map((m, idx) => (
            <div
              key={idx}
              className={`p-3.5 rounded-lg text-sm space-y-2 ${
                m.role === "user"
                  ? "bg-primary/15 border border-primary/30 ml-8"
                  : "bs-surface mr-8"
              }`}
            >
              <p className="whitespace-pre-line leading-relaxed">{m.content}</p>
              {m.sources && m.sources.length > 0 && (
                <div className="pt-2 border-t border-border space-y-1">
                  <p className="text-[11px] font-semibold text-muted">Sources:</p>
                  {m.sources.map((src, sIdx) => (
                    <div key={sIdx} className="text-[11px] text-primary">
                      • {src.document_title} — {src.section_title} (p.{src.page_start})
                    </div>
                  ))}
                </div>
              )}
            </div>
          ))}
          {error && <p className="text-xs text-red-400">{error}</p>}
        </div>

        <form onSubmit={sendQuestion} className="p-3 border-t border-border flex gap-2">
          <input
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            placeholder="Ask a question grounded in your documents..."
            className="bs-input text-sm"
          />
          <button
            type="submit"
            disabled={sending || selectedIds.length === 0 || !question.trim()}
            className="bs-btn-primary px-4 inline-flex items-center gap-1.5 text-sm"
          >
            <Send className="w-4 h-4" />
          </button>
        </form>
      </div>

      {/* Right Panel: Active Documents */}
      <div className="lg:col-span-4 bs-card p-4 space-y-3 h-fit">
        <h2 className="text-xs font-semibold uppercase tracking-wider text-muted">
          Active Documents ({selectedIds.length})
        </h2>
        {docs.length === 0 ? (
          <p className="text-xs text-muted">Upload a document first to chat with it.</p>
        ) : (
          <div className="space-y-2">
            {docs.map((d) => (
              <label
                key={d.id}
                className="flex items-center gap-2.5 p-2.5 rounded-lg bs-surface cursor-pointer text-xs"
              >
                <input
                  type="checkbox"
                  checked={selectedIds.includes(d.id)}
                  onChange={() => toggleDoc(d.id)}
                  className="accent-primary"
                />
                <span className="truncate flex-1">{d.title}</span>
                <span className="text-muted">{d.page_count}p</span>
              </label>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
