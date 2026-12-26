"use client";

import { useState } from "react";
import { ChevronDown, ShieldCheck, ShieldAlert } from "lucide-react";

import type { CRAGMetadataPayload, GuardrailStatusPayload } from "@/lib/api";

export function ReasoningLine({
  meta,
  guardrail,
  latencyMs,
  loading = false,
}: {
  meta?: CRAGMetadataPayload;
  guardrail?: GuardrailStatusPayload;
  latencyMs?: number;
  loading?: boolean;
}) {
  const [open, setOpen] = useState(false);

  if (loading) {
    return (
      <div className="mb-3 flex items-center gap-2 text-[12.5px]">
        <span className="h-2 w-2 rounded-full bg-[#C2410C]" />
        <span className="text-shimmer font-medium">
          Scanning guardrails, searching MCP connectors & verifying citations...
        </span>
      </div>
    );
  }

  if (!meta || !guardrail) return null;

  const isBlocked = guardrail.overall_status === "BLOCKED";
  const pct = Math.round(guardrail.average_entailment * 100);
  const seconds = ((latencyMs ?? 0) / 1000).toFixed(2);
  const summaryParts = [
    meta.cache_hit ? "Semantic cache hit" : `Route: ${meta.route}`,
    `${meta.documents_retrieved} docs`,
    `${pct}% verified`,
    `${seconds}s`,
  ];

  return (
    <div className="mb-4">
      <button
        type="button"
        onClick={() => setOpen((prev) => !prev)}
        className="group inline-flex items-center gap-2 rounded-full px-1 py-0.5 text-[12.5px] text-[#57534E] transition-colors hover:text-[#1C1917]"
      >
        {isBlocked ? (
          <ShieldAlert className="h-3.5 w-3.5 text-[#B91C1C]" strokeWidth={1.75} />
        ) : (
          <ShieldCheck className="h-3.5 w-3.5 text-[#15803D]" strokeWidth={1.75} />
        )}
        <span className="font-mono text-[11.5px] tabular-nums">
          {summaryParts.join(" · ")}
        </span>
        <ChevronDown
          className={`h-3.5 w-3.5 transition-transform ${open ? "rotate-180" : ""}`}
          strokeWidth={1.75}
        />
      </button>

      {open ? (
        <div className="mt-2 rounded-xl border border-[#E7E5E0] bg-white px-4 py-3 text-[12px] text-[#57534E]">
          <div className="flex flex-wrap items-center gap-2 font-mono text-[11px]">
            {meta.node_trace.map((node, idx) => (
              <span key={`${node}-${idx}`} className="inline-flex items-center gap-1.5">
                <span className="rounded-md bg-[#F4F3EF] px-2 py-0.5 text-[#1C1917]">
                  {node}
                </span>
                {idx < meta.node_trace.length - 1 ? <span>→</span> : null}
              </span>
            ))}
          </div>
          <div className="mt-2.5 flex flex-wrap gap-x-5 gap-y-1 text-[11.5px]">
            <span>
              Tier:{" "}
              <strong className="font-mono text-[#1C1917]">
                {meta.llm_tier_used || "deterministic"}
                {meta.llm_model_used ? ` · ${meta.llm_model_used}` : ""}
              </strong>
            </span>
            <span>
              CRAG score:{" "}
              <strong className="font-mono tabular-nums text-[#1C1917]">
                {(meta.average_relevance_score * 100).toFixed(0)}%
              </strong>
            </span>
            {guardrail.blocked_chunk_ids.length > 0 ? (
              <span className="text-[#B91C1C]">
                Blocked injections: {guardrail.blocked_chunk_ids.join(", ")}
              </span>
            ) : null}
            {guardrail.pii_redacted ? (
              <span className="text-[#B45309]">
                PII redacted: {guardrail.masked_entities.length} item(s)
              </span>
            ) : null}
          </div>
        </div>
      ) : null}
    </div>
  );
}
