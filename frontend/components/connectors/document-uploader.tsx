"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { ArrowRight, FileUp, Trash2 } from "lucide-react";

import { SourceBrandIcon } from "@/components/brand-icons";
import {
  type DocumentsListResponse,
  deleteDocument,
  fetchDocuments,
  ingestDocumentFile,
  ingestDocumentText,
} from "@/lib/api";

export function DocumentUploader() {
  const [docs, setDocs] = useState<DocumentsListResponse | null>(null);
  const [mode, setMode] = useState<"file" | "paste">("file");
  const [title, setTitle] = useState("");
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const fileRef = useRef<HTMLInputElement | null>(null);

  const load = async () => {
    const res = await fetchDocuments();
    if (res) setDocs(res);
  };

  useEffect(() => {
    load();
  }, []);

  const handleFileUpload = async (file: File) => {
    setBusy(true);
    setError(null);
    setMessage(null);
    try {
      const res = await ingestDocumentFile(file, title);
      setMessage(`Indexed ${res.source_id} ("${res.title}") — ${res.chunks_indexed} chunk(s).`);
      setTitle("");
      if (fileRef.current) fileRef.current.value = "";
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Upload failed.");
    } finally {
      setBusy(false);
    }
  };

  const handlePasteSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!title.trim() || !text.trim()) return;
    setBusy(true);
    setError(null);
    setMessage(null);
    try {
      const res = await ingestDocumentText(title.trim(), text.trim());
      setMessage(`Indexed ${res.source_id} ("${res.title}") — ${res.chunks_indexed} chunk(s).`);
      setTitle("");
      setText("");
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Ingestion failed.");
    } finally {
      setBusy(false);
    }
  };

  const handleDelete = async (sourceId: string) => {
    setError(null);
    setMessage(null);
    try {
      await deleteDocument(sourceId);
      setMessage(`Removed ${sourceId} from ChromaDB.`);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Delete failed.");
    }
  };

  return (
    <section className="rounded-2xl border border-[#E7E5E0] bg-white p-6">
      <div className="mb-4 flex flex-wrap items-start justify-between gap-3">
        <div>
          <p className="text-[10.5px] font-medium uppercase tracking-[0.08em] text-[#57534E]">
            Live Knowledge Base Ingestion
          </p>
          <h2 className="mt-1 font-serif text-[22px] font-normal text-[#1C1917]">
            Upload your own documents
          </h2>
          <p className="mt-0.5 text-[13px] text-[#57534E]">
            Files are chunked, embedded locally with FastEmbed (<code className="font-mono text-[11.5px]">bge-small-en-v1.5</code>), and indexed into ChromaDB + BM25 immediately.
          </p>
        </div>
        <div className="flex rounded-full bg-[#F4F3EF] p-0.5 text-[12px]">
          <button
            type="button"
            onClick={() => setMode("file")}
            className={`rounded-full px-3 py-1 transition-colors ${
              mode === "file" ? "bg-white font-medium text-[#1C1917] shadow-xs" : "text-[#57534E]"
            }`}
          >
            File (.pdf / .md / .txt)
          </button>
          <button
            type="button"
            onClick={() => setMode("paste")}
            className={`rounded-full px-3 py-1 transition-colors ${
              mode === "paste" ? "bg-white font-medium text-[#1C1917] shadow-xs" : "text-[#57534E]"
            }`}
          >
            Paste Text
          </button>
        </div>
      </div>

      {mode === "file" ? (
        <div className="grid gap-3 sm:grid-cols-[1fr_auto]">
          <input
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            placeholder="Optional document title (defaults to filename)"
            className="rounded-lg border border-[#E7E5E0] bg-[#FAF9F6] px-3 py-2 text-[13px] text-[#1C1917] focus:border-[#C2410C] focus:outline-none"
          />
          <label className="inline-flex cursor-pointer items-center justify-center gap-2 rounded-lg bg-[#1C1917] px-4 py-2 text-[13px] font-medium text-white transition-colors hover:bg-[#C2410C]">
            <FileUp className="h-4 w-4" strokeWidth={1.75} />
            {busy ? "Indexing..." : "Choose & Index"}
            <input
              ref={fileRef}
              type="file"
              accept=".pdf,.md,.txt"
              disabled={busy}
              className="hidden"
              onChange={(e) => {
                const file = e.target.files?.[0];
                if (file) handleFileUpload(file);
              }}
            />
          </label>
        </div>
      ) : (
        <form onSubmit={handlePasteSubmit} className="space-y-2.5">
          <input
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            placeholder="Document title (e.g., My Project Notes)"
            className="w-full rounded-lg border border-[#E7E5E0] bg-[#FAF9F6] px-3 py-2 text-[13px] text-[#1C1917] focus:border-[#C2410C] focus:outline-none"
          />
          <textarea
            rows={3}
            value={text}
            onChange={(e) => setText(e.target.value)}
            placeholder="Paste notes, spec paragraphs, or study material to index into ChromaDB..."
            className="w-full rounded-lg border border-[#E7E5E0] bg-[#FAF9F6] px-3 py-2 text-[13px] text-[#1C1917] focus:border-[#C2410C] focus:outline-none"
          />
          <button
            type="submit"
            disabled={busy || !title.trim() || !text.trim()}
            className="rounded-lg bg-[#1C1917] px-4 py-2 text-[13px] font-medium text-white transition-colors hover:bg-[#C2410C] disabled:opacity-40"
          >
            {busy ? "Embedding & indexing..." : "Embed & Index into ChromaDB"}
          </button>
        </form>
      )}

      {message ? (
        <p className="mt-3 rounded-lg bg-[#F0FDF4] px-3 py-2 text-[12.5px] text-[#15803D]">
          {message}
        </p>
      ) : null}
      {error ? (
        <p className="mt-3 rounded-lg bg-[#FEF2F2] px-3 py-2 text-[12.5px] text-[#B91C1C]">
          {error}
        </p>
      ) : null}

      {docs ? (
        <div className="mt-5 border-t border-[#E7E5E0] pt-4">
          <div className="mb-2.5 flex items-center justify-between text-[11.5px] text-[#57534E]">
            <span className="font-mono">
              {docs.total_documents} documents · {docs.total_chunks} chunks in ChromaDB
            </span>
          </div>
          <div className="max-h-[260px] divide-y divide-[#E7E5E0] overflow-y-auto rounded-xl border border-[#E7E5E0] bg-[#FAF9F6]">
            {docs.documents.map((doc) => (
              <div
                key={doc.source_id}
                className="flex items-center justify-between gap-3 px-3.5 py-2.5 text-[12.5px]"
              >
                <div className="flex min-w-0 items-center gap-2.5">
                  <SourceBrandIcon sourceType={doc.source_type} className="h-4 w-4 shrink-0" />
                  <div className="min-w-0">
                    <p className="truncate font-medium text-[#1C1917]">
                      <span className="mr-1.5 font-mono text-[11px] text-[#57534E]">
                        {doc.source_id}
                      </span>
                      {doc.title}
                    </p>
                    <p className="truncate text-[11px] text-[#57534E]">
                      {doc.chunk_count} chunk(s) · {doc.char_count} chars
                    </p>
                  </div>
                </div>
                <div className="flex shrink-0 items-center gap-2">
                  <Link
                    href={`/?q=${encodeURIComponent(`Summarize key facts from ${doc.source_id}`)}`}
                    className="inline-flex items-center gap-1 text-[11.5px] font-medium text-[#C2410C] hover:text-[#9A3412]"
                  >
                    Ask
                    <ArrowRight className="h-3 w-3" />
                  </Link>
                  {doc.source_type === "upload" ? (
                    <button
                      type="button"
                      onClick={() => handleDelete(doc.source_id)}
                      aria-label={`Delete ${doc.source_id}`}
                      className="rounded p-1 text-[#57534E] hover:bg-[#FEF2F2] hover:text-[#B91C1C]"
                    >
                      <Trash2 className="h-3.5 w-3.5" strokeWidth={1.75} />
                    </button>
                  ) : null}
                </div>
              </div>
            ))}
          </div>
        </div>
      ) : null}
    </section>
  );
}
