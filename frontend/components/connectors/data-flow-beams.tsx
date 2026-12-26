"use client";

import { GmailIcon, JiraIcon, NotionIcon } from "@/components/brand-icons";

/**
 * Curved animated SVG data-flow diagram illustrating MCP v2 ingestion into
 * Hybrid RRF + FlashRank and Verified Context.
 */
export function DataFlowBeams() {
  return (
    <div className="relative overflow-hidden rounded-2xl border border-[#E7E5E0] bg-white p-6">
      <p className="mb-4 text-[10.5px] font-medium uppercase tracking-[0.08em] text-[#57534E]">
        Live MCP v2 Pipeline Flow
      </p>

      <div className="relative flex flex-col items-center justify-between gap-6 md:flex-row">
        {/* Source Nodes */}
        <div className="z-10 flex flex-row gap-3 md:flex-col">
          {[
            { icon: <JiraIcon className="h-4 w-4" />, label: "Jira MCP", count: "6 issues" },
            { icon: <GmailIcon className="h-4 w-4" />, label: "Gmail MCP", count: "5 threads" },
            { icon: <NotionIcon className="h-4 w-4" />, label: "Notion MCP", count: "5 pages" },
          ].map((src) => (
            <div
              key={src.label}
              className="flex items-center gap-2.5 rounded-xl border border-[#E7E5E0] bg-[#FAF9F6] px-3 py-2"
            >
              {src.icon}
              <div>
                <p className="text-[12.5px] font-medium text-[#1C1917]">{src.label}</p>
                <p className="font-mono text-[10.5px] text-[#57534E]">{src.count}</p>
              </div>
            </div>
          ))}
        </div>

        {/* Animated SVG Beams */}
        <svg
          viewBox="0 0 180 140"
          className="hidden h-[140px] w-[180px] shrink-0 md:block"
          aria-hidden="true"
        >
          <path d="M0 24 C 90 24, 90 70, 180 70" stroke="#E7E5E0" strokeWidth="2" fill="none" />
          <path d="M0 70 C 90 70, 90 70, 180 70" stroke="#E7E5E0" strokeWidth="2" fill="none" />
          <path d="M0 116 C 90 116, 90 70, 180 70" stroke="#E7E5E0" strokeWidth="2" fill="none" />
          <path d="M0 24 C 90 24, 90 70, 180 70" stroke="#0052CC" strokeWidth="2" fill="none" className="beam-dash" />
          <path d="M0 70 C 90 70, 90 70, 180 70" stroke="#EA4335" strokeWidth="2" fill="none" className="beam-dash" />
          <path d="M0 116 C 90 116, 90 70, 180 70" stroke="#1C1917" strokeWidth="2" fill="none" className="beam-dash" />
        </svg>

        {/* Center Fusion Hub */}
        <div className="z-10 rounded-2xl border border-[#C2410C]/40 bg-[#FFF7ED] px-5 py-4 text-center">
          <p className="font-serif text-[17px] font-medium text-[#1C1917]">
            Hybrid RRF + FlashRank
          </p>
          <p className="mt-1 font-mono text-[11px] text-[#9A3412]">
            Dense bge-small + BM25 (k=60)
          </p>
          <p className="mt-0.5 font-mono text-[10.5px] text-[#57534E]">
            Sanitizer blocks GMAIL-999
          </p>
        </div>

        {/* Output Beam */}
        <svg
          viewBox="0 0 110 40"
          className="hidden h-[40px] w-[110px] shrink-0 md:block"
          aria-hidden="true"
        >
          <path d="M0 20 L110 20" stroke="#E7E5E0" strokeWidth="2" fill="none" />
          <path d="M0 20 L110 20" stroke="#15803D" strokeWidth="2" fill="none" className="beam-dash" />
        </svg>

        {/* Verified Context Output */}
        <div className="z-10 rounded-xl border border-[#15803D]/30 bg-[#F0FDF4] px-4 py-3 text-center">
          <p className="text-[12.5px] font-medium text-[#15803D]">Verified Context</p>
          <p className="mt-0.5 font-mono text-[11px] text-[#57534E]">Top-5 chunks · 0 PII</p>
        </div>
      </div>
    </div>
  );
}
