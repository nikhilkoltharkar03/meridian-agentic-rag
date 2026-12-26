"use client";

import { useEffect } from "react";
import { AnimatePresence, motion } from "motion/react";
import { ExternalLink, ShieldCheck, X } from "lucide-react";

import { SourceBrandIcon } from "@/components/brand-icons";
import type { CitationItem } from "@/lib/api";

export function CitationSheet({
  citation,
  onClose,
}: {
  citation: CitationItem | null;
  onClose: () => void;
}) {
  useEffect(() => {
    if (!citation) return;
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [citation, onClose]);

  return (
    <AnimatePresence>
      {citation ? (
        <motion.aside
          key={citation.source_id}
          initial={{ x: "100%", opacity: 0.6 }}
          animate={{ x: 0, opacity: 1 }}
          exit={{ x: "100%", opacity: 0 }}
          transition={{ type: "spring", stiffness: 320, damping: 32 }}
          className="fixed inset-y-0 right-0 z-40 flex w-full max-w-[400px] flex-col border-l border-[#E7E5E0] bg-white shadow-[-8px_0_32px_rgba(28,25,23,0.06)]"
        >
          <div className="flex items-start justify-between border-b border-[#E7E5E0] px-5 py-4">
            <div className="flex items-start gap-2.5">
              <SourceBrandIcon sourceType={citation.source_type} className="mt-0.5 h-5 w-5 shrink-0" />
              <div>
                <p className="font-mono text-[12px] font-medium text-[#1C1917]">
                  {citation.source_id}
                </p>
                <h3 className="mt-0.5 font-serif text-[18px] leading-snug text-[#1C1917]">
                  {citation.title}
                </h3>
              </div>
            </div>
            <button
              type="button"
              onClick={onClose}
              aria-label="Close source sheet"
              className="rounded-lg p-1.5 text-[#57534E] transition-colors hover:bg-[#F4F3EF] hover:text-[#1C1917]"
            >
              <X className="h-4 w-4" strokeWidth={1.75} />
            </button>
          </div>

          <div className="flex-1 overflow-y-auto px-5 py-5">
            <p className="mb-2 text-[10.5px] font-medium uppercase tracking-[0.08em] text-[#57534E]">
              Verified Entailed Premise
            </p>
            <div className="rounded-xl border border-[#E7E5E0] bg-[#FAF9F6] p-4 text-[14px] leading-7 text-[#1C1917]">
              <span className="marker-highlight">{citation.snippet}</span>
            </div>

            <div className="mt-6 rounded-xl border border-[#E7E5E0] bg-white p-4">
              <div className="flex items-center justify-between">
                <span className="flex items-center gap-1.5 text-[12px] font-medium text-[#1C1917]">
                  <ShieldCheck className="h-4 w-4 text-[#15803D]" strokeWidth={1.75} />
                  NLI Entailment Check
                </span>
                <span className="rounded-full bg-[#F0FDF4] px-2 py-0.5 font-mono text-[11px] font-medium text-[#15803D]">
                  {(citation.entailment_score * 100).toFixed(1)}%
                </span>
              </div>
              <div className="mt-3 h-2 w-full overflow-hidden rounded-full bg-[#F4F3EF]">
                <motion.div
                  initial={{ width: 0 }}
                  animate={{ width: `${Math.min(100, Math.round(citation.entailment_score * 100))}%` }}
                  transition={{ duration: 0.5, ease: [0.22, 1, 0.36, 1] }}
                  className="h-full rounded-full bg-[#15803D]"
                />
              </div>
              <p className="mt-2 font-mono text-[11px] text-[#57534E]">
                DeBERTa-v3 / overlap premise verification gate active.
              </p>
            </div>
          </div>

          {citation.url ? (
            <div className="border-t border-[#E7E5E0] px-5 py-3.5">
              <a
                href={citation.url}
                target="_blank"
                rel="noreferrer"
                className="inline-flex items-center gap-1.5 text-[12.5px] font-medium text-[#C2410C] hover:text-[#9A3412]"
              >
                Open source record
                <ExternalLink className="h-3.5 w-3.5" strokeWidth={1.75} />
              </a>
            </div>
          ) : null}
        </motion.aside>
      ) : null}
    </AnimatePresence>
  );
}
