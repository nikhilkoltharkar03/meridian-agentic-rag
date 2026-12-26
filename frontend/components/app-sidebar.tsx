"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  BarChart3,
  Cable,
  MessageSquareText,
  Plus,
  ShieldCheck,
} from "lucide-react";

import { MeridianLogo } from "@/components/brand-icons";

const NAV_ITEMS = [
  { href: "/", label: "Chat", icon: MessageSquareText },
  { href: "/connectors", label: "Connectors", icon: Cable, liveDot: true },
  { href: "/guardrails", label: "Guardrails", icon: ShieldCheck },
  { href: "/evaluations", label: "Evaluations", icon: BarChart3 },
];

const RECENT_THREADS = [
  { label: "Apollo blockers & DBA sync", query: "Why is Project Apollo delayed right now in Jira, and when is the DBA team deploying the fix?" },
  { label: "Q4 infrastructure cap", query: "@notion What is the approved Q4 cloud infrastructure cap for Project Apollo in NOTION-08?" },
  { label: "Escalate JIRA-1042 (HITL)", query: "Transition JIRA-1042 to Escalated / Blocked because of users table lock contention." },
];

export function AppSidebar() {
  const pathname = usePathname();

  return (
    <aside className="hidden w-[240px] shrink-0 flex-col border-r border-[#E7E5E0] bg-[#F3F1EC] px-3 py-4 md:flex">
      <Link href="/" className="mb-4 flex items-center gap-2.5 px-2">
        <MeridianLogo className="h-6 w-6 shrink-0" />
        <span className="font-serif text-[17px] font-medium tracking-tight text-[#1C1917]">
          Meridian RAG
        </span>
      </Link>

      <Link
        href="/"
        className="mb-6 flex items-center gap-2 rounded-lg border border-[#E7E5E0] bg-white px-3 py-2 text-[13px] font-medium text-[#1C1917] shadow-[0_1px_2px_rgba(28,25,23,0.04)] transition-colors hover:bg-[#FAF9F6]"
      >
        <Plus className="h-3.5 w-3.5 text-[#C2410C]" strokeWidth={2} />
        New thread
      </Link>

      <p className="mb-2 px-2 text-[10.5px] font-medium uppercase tracking-[0.08em] text-[#57534E]">
        Workspace
      </p>
      <nav className="space-y-0.5">
        {NAV_ITEMS.map((item) => {
          const isActive =
            item.href === "/" ? pathname === "/" : pathname.startsWith(item.href);
          const Icon = item.icon;
          return (
            <Link
              key={item.href}
              href={item.href}
              className={`flex items-center justify-between rounded-lg px-2.5 py-2 text-[13.5px] transition-colors ${
                isActive
                  ? "bg-[#EAE7E0] font-medium text-[#1C1917]"
                  : "text-[#57534E] hover:bg-[#EAE7E0]/60 hover:text-[#1C1917]"
              }`}
            >
              <span className="flex items-center gap-2.5">
                <Icon
                  className={`h-4 w-4 ${isActive ? "text-[#C2410C]" : "text-[#57534E]"}`}
                  strokeWidth={1.75}
                />
                {item.label}
              </span>
              {item.liveDot ? (
                <span className="h-1.5 w-1.5 rounded-full bg-[#15803D]" />
              ) : null}
            </Link>
          );
        })}
      </nav>

      <p className="mb-2 mt-7 px-2 text-[10.5px] font-medium uppercase tracking-[0.08em] text-[#57534E]">
        Recent Threads
      </p>
      <div className="space-y-0.5">
        {RECENT_THREADS.map((thread) => (
          <Link
            key={thread.label}
            href={`/?q=${encodeURIComponent(thread.query)}`}
            className="block truncate rounded-md px-2.5 py-1.5 text-[12.5px] text-[#57534E] transition-colors hover:bg-[#EAE7E0]/60 hover:text-[#1C1917]"
          >
            {thread.label}
          </Link>
        ))}
      </div>

      <div className="mt-auto pt-6">
        <div className="flex items-center gap-2 rounded-lg border border-[#E7E5E0] bg-white/80 px-2.5 py-2 text-[11.5px] text-[#57534E]">
          <span className="h-2 w-2 rounded-full bg-[#15803D]" />
          <span className="font-mono text-[11px]">Sandbox · Local ON</span>
        </div>
      </div>
    </aside>
  );
}
