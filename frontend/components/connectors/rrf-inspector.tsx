"use client";

import { useState } from "react";
import { Search } from "lucide-react";

import { SourceBrandIcon } from "@/components/brand-icons";
import { type RetrievalSearchResponse, searchHybridRetrieval } from "@/lib/api";

export function RRFInspector() {
  const [query, setQuery] = useState("Postgres lock timeout JIRA-1042");
  const [result, setResult] = useState<RetrievalSearchResponse | null>(null);
  const [busy, setBusy] = useState(false);

  const runSearch = async (e?: React.FormEvent) => {
    e?.preventDefault();
    if (!query.trim()) return;
    setBusy(true);
    const res = await searchHybridRetrieval(query.trim(), 5);
    setResult(res);
    setBusy(false);
  };

  return (
    <section className="rounded-2xl border border-[#E7E5E0] bg-white p-6">
      <div className="mb-4">
        <p className="text-[10.5px] font-medium uppercase tracking-[0.08em] text-[#57534E]">
          Live Hybrid Retrieval Inspector
        </p>
        <h2 className="mt-1 font-serif text-[22px] font-normal text-[#1C1917]">
          Dense + BM25 + RRF (k=60) + FlashRank
        </h2>
        <p className="mt-0.5 text-[13px] text-[#57534E]">
          Compare real cosine similarity, keyword BM25, Reciprocal Rank Fusion, and FlashRank ONNX scores side-by-side.
        </p>
      </div>

      <form onSubmit={runSearch} className="flex gap-2">
        <div className="relative flex-1">
          <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-[#57534E]" />
          <input
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Test a hybrid search query..."
            className="w-full rounded-lg border border-[#E7E5E0] bg-[#FAF9F6] py-2 pl-9 pr-3 text-[13.5px] text-[#1C1917] focus:border-[#C2410C] focus:outline-none"
          />
        </div>
        <button
          type="submit"
          disabled={busy || !query.trim()}
          className="rounded-lg bg-[#1C1917] px-4 py-2 text-[13px] font-medium text-white transition-colors hover:bg-[#C2410C] disabled:opacity-40"
        >
          {busy ? "Searching..." : "Inspect RRF"}
        </button>
      </form>

      {result ? (
        <div className="mt-5 space-y-4">
          <div className="flex flex-wrap items-center gap-3 font-mono text-[11px] text-[#57534E]">
            <span>Dense: {result.timings.dense_ms}ms</span>
            <span>BM25: {result.timings.sparse_ms}ms</span>
            <span>RRF: {result.timings.fusion_ms}ms</span>
            <span>FlashRank: {result.timings.rerank_ms}ms</span>
            <span className="font-medium text-[#1C1917]">
              Total: {result.timings.total_ms}ms
            </span>
            <span
              className={`rounded-full px-2 py-0.5 font-medium ${
                result.crag_passed
                  ? "bg-[#F0FDF4] text-[#15803D]"
                  : "bg-[#FFFBEB] text-[#B45309]"
              }`}
            >
              CRAG {(result.average_relevance_score * 100).toFixed(0)}%{" "}
              {result.crag_passed ? "PASS" : "REWRITE"}
            </span>
          </div>

          <div className="overflow-x-auto rounded-xl border border-[#E7E5E0]">
            <table className="w-full text-left text-[12.5px]">
              <thead className="border-b border-[#E7E5E0] bg-[#FAF9F6] text-[10.5px] uppercase tracking-[0.06em] text-[#57534E]">
                <tr>
                  <th className="px-3 py-2 font-medium">Source</th>
                  <th className="px-3 py-2 font-medium">Title</th>
                  <th className="px-3 py-2 text-right font-medium">Dense</th>
                  <th className="px-3 py-2 text-right font-medium">BM25</th>
                  <th className="px-3 py-2 text-right font-medium">RRF</th>
                  <th className="px-3 py-2 text-right font-medium">FlashRank</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#E7E5E0]">
                {result.candidates.map((cand) => (
                  <tr key={cand.chunk.chunk_id} className="hover:bg-[#FAF9F6]">
                    <td className="px-3 py-2">
                      <span className="inline-flex items-center gap-1.5 font-mono text-[11px] font-medium text-[#1C1917]">
                        <SourceBrandIcon sourceType={cand.chunk.source_type} className="h-3.5 w-3.5" />
                        {cand.chunk.source_id}
                      </span>
                    </td>
                    <td className="max-w-xs truncate px-3 py-2 text-[#1C1917]">
                      {cand.chunk.title}
                    </td>
                    <td className="px-3 py-2 text-right font-mono text-[11px] tabular-nums text-[#57534E]">
                      {cand.dense_rank ? `#${cand.dense_rank}` : "—"}
                    </td>
                    <td className="px-3 py-2 text-right font-mono text-[11px] tabular-nums text-[#57534E]">
                      {cand.sparse_rank ? `#${cand.sparse_rank}` : "—"}
                    </td>
                    <td className="px-3 py-2 text-right font-mono text-[11px] tabular-nums text-[#1C1917]">
                      {cand.rrf_score.toFixed(4)}
                    </td>
                    <td className="px-3 py-2 text-right font-mono text-[11px] font-medium tabular-nums text-[#15803D]">
                      {cand.rerank_score !== null ? cand.rerank_score.toFixed(3) : "—"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      ) : null}
    </section>
  );
}
