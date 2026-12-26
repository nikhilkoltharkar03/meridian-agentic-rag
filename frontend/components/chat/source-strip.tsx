"use client";

import { SourceBrandIcon } from "@/components/brand-icons";
import type { CitationItem } from "@/lib/api";

export function SourceStrip({
  citations,
  activeSourceId,
  onSelect,
}: {
  citations: CitationItem[];
  activeSourceId?: string | null;
  onSelect: (citation: CitationItem) => void;
}) {
  if (citations.length === 0) return null;

  return (
    <div className="mb-4">
      <p className="mb-2 text-[10.5px] font-medium uppercase tracking-[0.08em] text-[#57534E]">
        Sources
      </p>
      <div className="flex flex-wrap gap-2">
        {citations.map((cit) => {
          const isSelected = activeSourceId === cit.source_id;
          return (
            <button
              key={cit.source_id}
              type="button"
              onClick={() => onSelect(cit)}
              className={`flex max-w-[230px] items-center gap-2 rounded-xl border px-3 py-2 text-left transition-all ${
                isSelected
                  ? "border-[#C2410C] bg-[#FFF7ED] shadow-xs"
                  : "border-[#E7E5E0] bg-white hover:border-[#D6D3CD] hover:bg-[#FAF9F6]"
              }`}
            >
              <SourceBrandIcon sourceType={cit.source_type} className="h-4 w-4 shrink-0" />
              <div className="min-w-0">
                <p className="truncate font-mono text-[11px] font-medium text-[#1C1917]">
                  {cit.source_id}
                </p>
                <p className="truncate text-[11px] text-[#57534E]">{cit.title}</p>
              </div>
            </button>
          );
        })}
      </div>
    </div>
  );
}
