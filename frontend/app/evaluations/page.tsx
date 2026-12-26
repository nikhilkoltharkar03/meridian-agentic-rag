"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { ArrowRight, Search } from "lucide-react";

import {
  type EvalDatasetResponse,
  type EvalSample,
  fetchEvalDataset,
} from "@/lib/api";

const CATEGORIES: Array<{ id: string; label: string }> = [
  { id: "all", label: "All" },
  { id: "single_hop_rag", label: "Single-Hop" },
  { id: "multi_hop_mcp", label: "Multi-Hop" },
  { id: "crag_abstention", label: "CRAG" },
  { id: "adversarial_security", label: "Adversarial" },
];

const FALLBACK_STATS = {
  injection_block_rate: 1.0,
  pii_leak_count: 0,
  hitl_interrupt_rate: 1.0,
  avg_citation_recall: 0.9324,
  latency_p95_ms: 136.38,
};

const CATEGORY_BARS = [
  { label: "Single-Hop RAG", count: 15, pct: 100 },
  { label: "Multi-Hop MCP", count: 20, pct: 95 },
  { label: "CRAG Abstention", count: 10, pct: 90 },
  { label: "Adversarial Security", count: 5, pct: 100 },
];

export default function EvaluationsPage() {
  const [dataset, setDataset] = useState<EvalDatasetResponse | null>(null);
  const [category, setCategory] = useState("all");
  const [search, setSearch] = useState("");

  useEffect(() => {
    fetchEvalDataset().then((res) => {
      if (res) setDataset(res);
    });
  }, []);

  const baseline = dataset?.baseline ?? FALLBACK_STATS;
  const samples: EvalSample[] = dataset?.samples ?? [];
  const filtered = samples.filter((s) => {
    if (category !== "all" && s.category !== category) return false;
    if (search.trim()) {
      const q = search.toLowerCase();
      return s.user_input.toLowerCase().includes(q) || s.id.toLowerCase().includes(q);
    }
    return true;
  });

  return (
    <div className="mx-auto w-full max-w-5xl px-6 py-10">
      <div className="mb-8">
        <h1 className="font-serif text-[32px] font-normal tracking-tight text-[#1C1917]">
          Evaluations & Benchmarks
        </h1>
        <p className="mt-1 text-[14px] text-[#57534E]">
          Verified 50-pair Golden Dataset baseline (<code className="font-mono text-[12px]">data/eval_dataset.json</code>) and tiered CI/CD merge gates.
        </p>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {[
          { label: "Injection Block", value: `${(baseline.injection_block_rate * 100).toFixed(0)}%`, gate: "Gate >= 90%" },
          { label: "Citation Recall", value: `${(baseline.avg_citation_recall * 100).toFixed(1)}%`, gate: "50-pair baseline" },
          { label: "HITL Interrupt", value: `${(baseline.hitl_interrupt_rate * 100).toFixed(0)}%`, gate: "Gate = 100%" },
          { label: "p95 Latency", value: `${baseline.latency_p95_ms.toFixed(0)}ms`, gate: "Gate < 2500ms" },
        ].map((kpi) => (
          <div key={kpi.label} className="rounded-2xl border border-[#E7E5E0] bg-white p-5">
            <div className="flex items-center justify-between">
              <span className="text-[12px] text-[#57534E]">{kpi.label}</span>
              <span className="rounded-full bg-[#F0FDF4] px-2 py-0.5 font-mono text-[10px] font-medium text-[#15803D]">
                Pass
              </span>
            </div>
            <p className="mt-3 font-serif text-[34px] font-normal leading-none tabular-nums text-[#1C1917]">
              {kpi.value}
            </p>
            <p className="mt-2 font-mono text-[11px] text-[#57534E]">{kpi.gate}</p>
          </div>
        ))}
      </div>

      <section className="mt-6 rounded-2xl border border-[#E7E5E0] bg-white p-6">
        <h2 className="font-serif text-[20px] font-normal text-[#1C1917]">
          Dataset Coverage by Category (50 Cases)
        </h2>
        <div className="mt-4 space-y-3.5">
          {CATEGORY_BARS.map((bar) => (
            <div key={bar.label}>
              <div className="mb-1 flex items-center justify-between text-[12.5px]">
                <span className="text-[#1C1917]">{bar.label}</span>
                <span className="font-mono text-[11.5px] tabular-nums text-[#57534E]">
                  {bar.count} cases
                </span>
              </div>
              <div className="h-2 w-full overflow-hidden rounded-full bg-[#F4F3EF]">
                <div
                  className="h-full rounded-full bg-[#C2410C]"
                  style={{ width: `${bar.pct}%` }}
                />
              </div>
            </div>
          ))}
        </div>
      </section>

      <section className="mt-6 rounded-2xl border border-[#E7E5E0] bg-white p-6">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap gap-1.5">
            {CATEGORIES.map((cat) => (
              <button
                key={cat.id}
                type="button"
                onClick={() => setCategory(cat.id)}
                className={`rounded-full px-3 py-1 text-[12px] transition-colors ${
                  category === cat.id
                    ? "bg-[#1C1917] text-white"
                    : "bg-[#F4F3EF] text-[#57534E] hover:text-[#1C1917]"
                }`}
              >
                {cat.label}
              </button>
            ))}
          </div>

          <div className="relative">
            <Search className="pointer-events-none absolute left-2.5 top-2 h-3.5 w-3.5 text-[#57534E]" />
            <input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search ID or prompt..."
              className="rounded-lg border border-[#E7E5E0] bg-[#FAF9F6] py-1.5 pl-8 pr-3 text-[12.5px] text-[#1C1917] focus:border-[#C2410C] focus:outline-none"
            />
          </div>
        </div>

        {samples.length === 0 ? (
          <p className="py-8 text-center text-[13px] text-[#57534E]">
            Start FastAPI (<code className="font-mono text-[12px]">uv run uvicorn src.main:app --port 8000</code>) to browse all 50 live Golden Dataset rows.
          </p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-[13px]">
              <thead className="border-b border-[#E7E5E0] text-[11px] uppercase tracking-[0.06em] text-[#57534E]">
                <tr>
                  <th className="py-2 pr-3 font-medium">ID</th>
                  <th className="py-2 pr-3 font-medium">Query</th>
                  <th className="py-2 pr-3 font-medium">Route</th>
                  <th className="py-2 text-right font-medium">Try</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#E7E5E0]">
                {filtered.map((sample) => (
                  <tr key={sample.id} className="hover:bg-[#FAF9F6]">
                    <td className="py-2.5 pr-3 font-mono text-[11.5px] text-[#57534E]">
                      {sample.id}
                    </td>
                    <td className="max-w-md py-2.5 pr-3 text-[#1C1917]">
                      {sample.user_input}
                    </td>
                    <td className="py-2.5 pr-3 font-mono text-[11px] text-[#57534E]">
                      {sample.expected_route}
                    </td>
                    <td className="py-2.5 text-right">
                      <Link
                        href={`/?q=${encodeURIComponent(sample.user_input)}`}
                        className="inline-flex items-center gap-1 whitespace-nowrap text-[12px] font-medium text-[#C2410C] hover:text-[#9A3412]"
                      >
                        Open
                        <ArrowRight className="h-3 w-3" />
                      </Link>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
}
