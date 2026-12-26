"use client";

import { useState } from "react";
import { AlertTriangle, Check, X } from "lucide-react";

import type { PendingActionPayload } from "@/lib/api";

export function HITLApprovalBar({
  pending,
  busy,
  onDecision,
}: {
  pending: PendingActionPayload;
  busy: boolean;
  onDecision: (
    decision: "APPROVED" | "REJECTED" | "MODIFIED",
    modifiedPayload?: Record<string, unknown>
  ) => void;
}) {
  const initialStatus = String(pending.proposed_state?.new_status ?? "");
  const [statusValue, setStatusValue] = useState(initialStatus);

  const handleApprove = () => {
    if (statusValue && statusValue !== initialStatus) {
      onDecision("MODIFIED", { new_status: statusValue });
    } else {
      onDecision("APPROVED");
    }
  };

  return (
    <div className="my-4 rounded-xl border border-[#E7E5E0] border-l-4 border-l-[#B45309] bg-white p-4 shadow-[0_1px_3px_rgba(28,25,23,0.05)]">
      <div className="flex items-start gap-2.5">
        <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-[#B45309]" strokeWidth={1.75} />
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-[13px] font-medium text-[#1C1917]">
              Action requires approval
            </span>
            <span className="rounded-md bg-[#FFFBEB] px-2 py-0.5 font-mono text-[11px] text-[#B45309]">
              {pending.tool_name}
            </span>
          </div>
          <p className="mt-1 text-[12.5px] text-[#57534E]">{pending.reason}</p>

          <div className="mt-3 grid gap-2 rounded-lg bg-[#FAF9F6] p-3 font-mono text-[11.5px] text-[#1C1917]">
            <div>
              Target: <strong>{pending.target_id}</strong>
            </div>
            {pending.before_state?.status ? (
              <div>
                Current status: <span className="text-[#57534E]">{String(pending.before_state.status)}</span>
              </div>
            ) : null}
            {initialStatus ? (
              <label className="flex flex-wrap items-center gap-2">
                <span className="text-[#57534E]">Proposed status:</span>
                <input
                  value={statusValue}
                  onChange={(e) => setStatusValue(e.target.value)}
                  className="rounded border border-[#E7E5E0] bg-white px-2 py-1 text-[11.5px] text-[#1C1917] focus:border-[#C2410C] focus:outline-none"
                />
              </label>
            ) : null}
          </div>

          <div className="mt-3 flex items-center justify-end gap-2">
            <button
              type="button"
              disabled={busy}
              onClick={() => onDecision("REJECTED")}
              className="inline-flex items-center gap-1.5 rounded-lg border border-[#E7E5E0] bg-white px-3 py-1.5 text-[12.5px] font-medium text-[#57534E] transition-colors hover:bg-[#FEF2F2] hover:text-[#B91C1C] disabled:opacity-50"
            >
              <X className="h-3.5 w-3.5" strokeWidth={1.75} />
              Reject
            </button>
            <button
              type="button"
              disabled={busy}
              onClick={handleApprove}
              className="inline-flex items-center gap-1.5 rounded-lg bg-[#1C1917] px-3.5 py-1.5 text-[12.5px] font-medium text-white transition-colors hover:bg-[#C2410C] disabled:opacity-50"
            >
              <Check className="h-3.5 w-3.5" strokeWidth={2} />
              {busy ? "Executing..." : "Approve & run"}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
