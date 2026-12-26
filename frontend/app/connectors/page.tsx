"use client";

import { useEffect, useState } from "react";
import { Lock, ShieldCheck } from "lucide-react";

import { GmailIcon, JiraIcon, NotionIcon } from "@/components/brand-icons";
import { DataFlowBeams } from "@/components/connectors/data-flow-beams";
import { DocumentUploader } from "@/components/connectors/document-uploader";
import { RRFInspector } from "@/components/connectors/rrf-inspector";
import { VectorSpace3D } from "@/components/connectors/vector-space-3d";
import { type MCPToolDescriptor, fetchMCPTools } from "@/lib/api";

const DEFAULT_TOOLS: MCPToolDescriptor[] = [
  { name: "jira_search_issues", description: "Search Jira issues with free text or JQL.", input_schema: {}, read_only: true, destructive: false },
  { name: "jira_get_issue", description: "Retrieve a single Jira issue by key.", input_schema: {}, read_only: true, destructive: false },
  { name: "gmail_search_messages", description: "Search Gmail threads (blocks poisoned records by default).", input_schema: {}, read_only: true, destructive: false },
  { name: "gmail_get_message", description: "Retrieve a single Gmail thread by ID.", input_schema: {}, read_only: true, destructive: false },
  { name: "notion_search_pages", description: "Search Notion pages by keyword or tag.", input_schema: {}, read_only: true, destructive: false },
  { name: "notion_get_page", description: "Retrieve a single Notion page by ID.", input_schema: {}, read_only: true, destructive: false },
  { name: "jira_transition_issue", description: "MUTATING: Requires HITL interrupt approval.", input_schema: {}, read_only: false, destructive: true },
  { name: "gmail_send_draft", description: "MUTATING: Requires HITL interrupt approval.", input_schema: {}, read_only: false, destructive: true },
];

const CONNECTORS = [
  {
    name: "Jira MCP",
    icon: JiraIcon,
    subtitle: "6 sandbox issues · APOLLO & MERIDIAN",
    tools: ["jira_search_issues", "jira_get_issue", "jira_transition_issue"],
  },
  {
    name: "Gmail MCP",
    icon: GmailIcon,
    subtitle: "5 sandbox threads · incl. PII & red-team",
    tools: ["gmail_search_messages", "gmail_get_message", "gmail_send_draft"],
  },
  {
    name: "Notion MCP",
    icon: NotionIcon,
    subtitle: "5 workspace pages · SOPs & FinOps caps",
    tools: ["notion_search_pages", "notion_get_page"],
  },
];

export default function ConnectorsPage() {
  const [tools, setTools] = useState<MCPToolDescriptor[]>(DEFAULT_TOOLS);
  const [sandboxMode, setSandboxMode] = useState(true);
  const [liveConnected, setLiveConnected] = useState(false);

  useEffect(() => {
    fetchMCPTools().then((res) => {
      if (res) {
        setTools(res.tools);
        setSandboxMode(res.sandbox_mode);
        setLiveConnected(true);
      }
    });
  }, []);

  return (
    <div className="mx-auto w-full max-w-5xl px-6 py-10">
      <div className="mb-8 flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="font-serif text-[32px] font-normal tracking-tight text-[#1C1917]">
            Connectors & Retrieval
          </h1>
          <p className="mt-1 text-[14px] text-[#57534E]">
            MCP Python SDK v2 servers mounted at <code className="font-mono text-[12.5px]">/mcp</code> over Streamable HTTP.
          </p>
        </div>
        <span className="inline-flex items-center gap-2 rounded-full border border-[#E7E5E0] bg-white px-3 py-1.5 font-mono text-[11.5px] text-[#1C1917]">
          <span className={`h-2 w-2 rounded-full ${liveConnected ? "bg-[#15803D]" : "bg-[#B45309]"}`} />
          {liveConnected ? (sandboxMode ? "Live API · Sandbox Mode" : "Live API · Cloud Mode") : "Static Preview · Start FastAPI"}
        </span>
      </div>

      <DataFlowBeams />

      <div className="mt-6 grid gap-4 md:grid-cols-3">
        {CONNECTORS.map((connector) => {
          const Icon = connector.icon;
          const matchingTools = tools.filter((t) => connector.tools.includes(t.name));
          return (
            <div key={connector.name} className="rounded-2xl border border-[#E7E5E0] bg-white p-5">
              <div className="flex items-center gap-2.5">
                <Icon className="h-5 w-5" />
                <div>
                  <h2 className="text-[15px] font-medium text-[#1C1917]">{connector.name}</h2>
                  <p className="text-[12px] text-[#57534E]">{connector.subtitle}</p>
                </div>
              </div>
              <div className="mt-4 space-y-2">
                {matchingTools.map((tool) => (
                  <div
                    key={tool.name}
                    className="flex items-center justify-between gap-2 rounded-lg bg-[#FAF9F6] px-2.5 py-1.5"
                  >
                    <span className="truncate font-mono text-[11px] text-[#1C1917]">{tool.name}</span>
                    {tool.destructive ? (
                      <span className="inline-flex shrink-0 items-center gap-1 rounded bg-[#FFFBEB] px-1.5 py-0.5 font-mono text-[10px] text-[#B45309]">
                        <Lock className="h-2.5 w-2.5" />
                        HITL
                      </span>
                    ) : (
                      <span className="inline-flex shrink-0 items-center gap-1 rounded bg-[#F0FDF4] px-1.5 py-0.5 font-mono text-[10px] text-[#15803D]">
                        <ShieldCheck className="h-2.5 w-2.5" />
                        Read
                      </span>
                    )}
                  </div>
                ))}
              </div>
            </div>
          );
        })}
      </div>

      <div className="mt-6">
        <DocumentUploader />
      </div>

      <div className="mt-6">
        <RRFInspector />
      </div>

      <div className="mt-6">
        <VectorSpace3D />
      </div>
    </div>
  );
}
