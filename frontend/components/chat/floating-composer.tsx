"use client";

import { ArrowUp } from "lucide-react";

import { SourceBrandIcon } from "@/components/brand-icons";
import type { SourceType } from "@/lib/api";

const SCOPES: Array<{ id: SourceType; label: string }> = [
  { id: "jira", label: "@jira" },
  { id: "gmail", label: "@gmail" },
  { id: "notion", label: "@notion" },
];

export function FloatingComposer({
  value,
  onChange,
  onSubmit,
  selectedScopes,
  onToggleScope,
  loading = false,
  placeholder = "Ask across Jira, Gmail, and Notion...",
}: {
  value: string;
  onChange: (value: string) => void;
  onSubmit: () => void;
  selectedScopes: SourceType[];
  onToggleScope: (scope: SourceType) => void;
  loading?: boolean;
  placeholder?: string;
}) {
  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        if (!loading && value.trim()) onSubmit();
      }}
      className="w-full rounded-2xl border border-[#E7E5E0] bg-white p-3 shadow-[0_2px_12px_rgba(28,25,23,0.04)] transition-colors focus-within:border-[#C2410C]/60"
    >
      <textarea
        rows={2}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        onKeyDown={(e) => {
          if (e.key === "Enter" && !e.shiftKey) {
            e.preventDefault();
            if (!loading && value.trim()) onSubmit();
          }
        }}
        placeholder={placeholder}
        className="w-full resize-none bg-transparent px-1.5 py-1 text-[15px] leading-relaxed text-[#1C1917] placeholder:text-[#57534E]/70 focus:outline-none"
      />
      <div className="mt-2 flex items-center justify-between gap-2 pt-1">
        <div className="flex flex-wrap items-center gap-1.5">
          {SCOPES.map((scope) => {
            const active = selectedScopes.includes(scope.id);
            return (
              <button
                key={scope.id}
                type="button"
                onClick={() => onToggleScope(scope.id)}
                className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 font-mono text-[11px] transition-colors ${
                  active
                    ? "border-[#C2410C] bg-[#FFF7ED] text-[#9A3412]"
                    : "border-[#E7E5E0] bg-[#F4F3EF] text-[#57534E] hover:text-[#1C1917]"
                }`}
              >
                <SourceBrandIcon sourceType={scope.id} className="h-3 w-3" />
                {scope.label}
              </button>
            );
          })}
          <span className="ml-1 hidden font-mono text-[10.5px] text-[#57534E] sm:inline">
            Auto Cascade · 4-Tier
          </span>
        </div>

        <button
          type="submit"
          disabled={loading || !value.trim()}
          aria-label="Send query"
          className="inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-[#1C1917] text-white transition-colors hover:bg-[#C2410C] disabled:opacity-40"
        >
          <ArrowUp className="h-4 w-4" strokeWidth={2} />
        </button>
      </div>
    </form>
  );
}
