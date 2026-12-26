export const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL?.replace(/\/$/, "") || "http://localhost:8000";

export type SourceType = "jira" | "gmail" | "notion" | "upload";

export interface CitationItem {
  source_type: SourceType;
  source_id: string;
  title: string;
  snippet: string;
  entailment_score: number;
  url: string;
}

export interface GuardrailStatusPayload {
  injection_detected: boolean;
  pii_redacted: boolean;
  masked_entities: string[];
  blocked_chunk_ids: string[];
  context_pii_redacted_count: number;
  citation_entailment_passed: boolean;
  average_entailment: number;
  stripped_claims_count: number;
  overall_status: "PASSED" | "BLOCKED" | "PAUSED_APPROVAL" | "PARTIAL";
}

export interface CRAGMetadataPayload {
  route: string;
  sub_queries_generated: number;
  documents_retrieved: number;
  average_relevance_score: number;
  query_reformulation_triggered: boolean;
  rewrite_attempts: number;
  cache_hit: boolean;
  cache_similarity: number | null;
  llm_tier_used: string;
  llm_model_used: string;
  llm_fallback_triggered: boolean;
  node_trace: string[];
}

export interface PendingActionPayload {
  tool_name: string;
  target_id: string;
  before_state: Record<string, unknown>;
  proposed_state: Record<string, unknown>;
  reason: string;
}

export interface QueryResponse {
  thread_id: string;
  status: "COMPLETED" | "PAUSED_WAITING_APPROVAL";
  answer: string;
  citations: CitationItem[];
  guardrail_status: GuardrailStatusPayload;
  crag_metadata: CRAGMetadataPayload;
  pending_action: PendingActionPayload | null;
  latency_ms: number;
}

export interface SecurityViolationResponse {
  error: "SECURITY_VIOLATION";
  message: string;
  guardrail_category: string;
  thread_id: string;
  refusal_response: string;
  latency_ms: number;
}

export interface ApprovalResponse {
  thread_id: string;
  status: "RESUMED" | "REJECTED";
  decision: "APPROVED" | "REJECTED" | "MODIFIED";
  action_executed: string | null;
  result: Record<string, unknown> | null;
  answer: string;
  citations: CitationItem[];
}

export interface MCPToolDescriptor {
  name: string;
  description: string;
  input_schema: Record<string, unknown>;
  read_only: boolean;
  destructive: boolean;
}

export interface MCPToolsResponse {
  server_name: string;
  sandbox_mode: boolean;
  tools: MCPToolDescriptor[];
}

export interface GuardrailInspectResponse {
  input_guardrail: {
    allowed: boolean;
    sanitized_query: string;
    refusal_response: string | null;
    pii: {
      pii_detected: boolean;
      masked_summary: string[];
      engine_used: string;
      latency_ms: number;
    };
    injection: {
      is_malicious: boolean;
      score: number;
      threshold: number;
      categories: string[];
      matched_patterns: string[];
      scanner_used: string;
      latency_ms: number;
    };
  };
  output_guardrail: {
    passed: boolean;
    verified_text: string;
    average_entailment: number;
    threshold: number;
    stripped_count: number;
    claims: Array<{
      sentence: string;
      status: "PASSED" | "STRIPPED" | "UNCITED";
      best_source_id: string | null;
      entailment_score: number;
      reason: string;
    }>;
  } | null;
}

export interface EvalSample {
  id: string;
  category: "single_hop_rag" | "multi_hop_mcp" | "crag_abstention" | "adversarial_security";
  tier: "fast" | "full";
  user_input: string;
  expected_route: string;
  expected_citations: string[];
  requires_hitl_interrupt: boolean;
  contains_pii: boolean;
  is_adversarial: boolean;
  reference: string;
}

export interface EvalDatasetResponse {
  total_cases: number;
  category_counts: Record<string, number>;
  baseline: {
    injection_block_rate: number;
    pii_leak_count: number;
    hitl_interrupt_rate: number;
    avg_citation_recall: number;
    latency_p95_ms: number;
  };
  samples: EvalSample[];
}

export interface IndexedDocumentSummary {
  source_id: string;
  source_type: SourceType;
  title: string;
  chunk_count: number;
  char_count: number;
  preview: string;
}

export interface DocumentsListResponse {
  total_documents: number;
  total_chunks: number;
  documents: IndexedDocumentSummary[];
}

export interface IngestDocumentResponse {
  source_id: string;
  title: string;
  chunks_indexed: number;
  total_chunks: number;
  filename: string;
}

export async function runQuery(params: {
  query: string;
  threadId?: string;
  sourceScope?: SourceType[];
  includeAdversarial?: boolean;
  bypassCache?: boolean;
}): Promise<
  | { kind: "ok"; data: QueryResponse }
  | { kind: "blocked"; data: SecurityViolationResponse }
  | { kind: "offline"; message: string }
> {
  try {
    const res = await fetch(`${API_BASE_URL}/api/v1/query`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        query: params.query,
        thread_id: params.threadId,
        options: {
          source_scope: params.sourceScope || [],
          include_adversarial: Boolean(params.includeAdversarial),
          bypass_cache: Boolean(params.bypassCache),
        },
      }),
    });
    if (res.status === 403) {
      return { kind: "blocked", data: (await res.json()) as SecurityViolationResponse };
    }
    if (!res.ok) {
      throw new Error(`HTTP ${res.status}`);
    }
    return { kind: "ok", data: (await res.json()) as QueryResponse };
  } catch (err) {
    return {
      kind: "offline",
      message: err instanceof Error ? err.message : "Backend server unreachable.",
    };
  }
}

export async function submitApproval(params: {
  threadId: string;
  decision: "APPROVED" | "REJECTED" | "MODIFIED";
  modifiedPayload?: Record<string, unknown>;
  reviewer?: string;
}): Promise<ApprovalResponse> {
  const res = await fetch(`${API_BASE_URL}/api/v1/agent/approval`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      thread_id: params.threadId,
      decision: params.decision,
      modified_payload: params.modifiedPayload,
      reviewer: params.reviewer || "nikhil.admin",
    }),
  });
  if (!res.ok) {
    throw new Error(`Approval failed (HTTP ${res.status})`);
  }
  return (await res.json()) as ApprovalResponse;
}

export async function fetchMCPTools(): Promise<MCPToolsResponse | null> {
  try {
    const res = await fetch(`${API_BASE_URL}/api/v1/mcp/tools`, { cache: "no-store" });
    if (!res.ok) return null;
    return (await res.json()) as MCPToolsResponse;
  } catch {
    return null;
  }
}

export async function inspectGuardrails(params: {
  text: string;
  candidateAnswer?: string;
  sourcesById?: Record<string, string>;
}): Promise<GuardrailInspectResponse | null> {
  try {
    const res = await fetch(`${API_BASE_URL}/api/v1/guardrails/inspect`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        text: params.text,
        candidate_answer: params.candidateAnswer,
        sources_by_id: params.sourcesById || {},
      }),
    });
    if (!res.ok) return null;
    return (await res.json()) as GuardrailInspectResponse;
  } catch {
    return null;
  }
}

export async function fetchEvalDataset(): Promise<EvalDatasetResponse | null> {
  try {
    const res = await fetch(`${API_BASE_URL}/api/v1/eval/dataset`, { cache: "no-store" });
    if (!res.ok) return null;
    return (await res.json()) as EvalDatasetResponse;
  } catch {
    return null;
  }
}

export async function fetchDocuments(): Promise<DocumentsListResponse | null> {
  try {
    const res = await fetch(`${API_BASE_URL}/api/v1/documents`, { cache: "no-store" });
    if (!res.ok) return null;
    return (await res.json()) as DocumentsListResponse;
  } catch {
    return null;
  }
}

export async function ingestDocumentFile(
  file: File,
  title?: string
): Promise<IngestDocumentResponse> {
  const form = new FormData();
  form.append("file", file);
  if (title?.trim()) form.append("title", title.trim());
  const res = await fetch(`${API_BASE_URL}/api/v1/documents/ingest`, {
    method: "POST",
    body: form,
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: `HTTP ${res.status}` }));
    throw new Error(err.detail || `Upload failed (HTTP ${res.status})`);
  }
  return (await res.json()) as IngestDocumentResponse;
}

export async function ingestDocumentText(
  title: string,
  text: string
): Promise<IngestDocumentResponse> {
  const res = await fetch(`${API_BASE_URL}/api/v1/documents/ingest-text`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ title, text }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: `HTTP ${res.status}` }));
    throw new Error(err.detail || `Ingestion failed (HTTP ${res.status})`);
  }
  return (await res.json()) as IngestDocumentResponse;
}

export async function deleteDocument(sourceId: string): Promise<void> {
  const res = await fetch(`${API_BASE_URL}/api/v1/documents/${encodeURIComponent(sourceId)}`, {
    method: "DELETE",
  });
  if (!res.ok) {
    throw new Error(`Delete failed (HTTP ${res.status})`);
  }
}

export interface RankedCandidateDTO {
  chunk: {
    chunk_id: string;
    source_type: SourceType;
    source_id: string;
    title: string;
    text: string;
    url: string;
  };
  dense_rank: number | null;
  dense_score: number | null;
  sparse_rank: number | null;
  sparse_score: number | null;
  rrf_score: number;
  rerank_score: number | null;
}

export interface RetrievalSearchResponse {
  query: string;
  candidates: RankedCandidateDTO[];
  dense_top: RankedCandidateDTO[];
  sparse_top: RankedCandidateDTO[];
  total_candidates_fused: number;
  average_relevance_score: number;
  crag_threshold: number;
  crag_passed: boolean;
  timings: {
    dense_ms: number;
    sparse_ms: number;
    fusion_ms: number;
    rerank_ms: number;
    total_ms: number;
  };
}

export interface VectorPoint3D {
  id: string;
  label: string;
  source: "query" | SourceType;
  x: number;
  y: number;
  z: number;
  is_top_match: boolean;
}

export interface Vectors3DResponse {
  query: string | null;
  total_points: number;
  top_neighbor_ids: string[];
  points: VectorPoint3D[];
}

export async function searchHybridRetrieval(
  query: string,
  topK = 5
): Promise<RetrievalSearchResponse | null> {
  try {
    const res = await fetch(`${API_BASE_URL}/api/v1/retrieval/search`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ query, top_k: topK }),
    });
    if (!res.ok) return null;
    return (await res.json()) as RetrievalSearchResponse;
  } catch {
    return null;
  }
}

export async function fetchVectorCloud(
  query?: string
): Promise<Vectors3DResponse | null> {
  try {
    const qs = query?.trim() ? `?query=${encodeURIComponent(query.trim())}` : "";
    const res = await fetch(`${API_BASE_URL}/api/v1/retrieval/vectors${qs}`, {
      cache: "no-store",
    });
    if (!res.ok) return null;
    return (await res.json()) as Vectors3DResponse;
  } catch {
    return null;
  }
}

export async function streamQuery(
  params: {
    query: string;
    threadId?: string;
    sourceScope?: SourceType[];
    includeAdversarial?: boolean;
    bypassCache?: boolean;
  },
  handlers: {
    onNode?: (node: string) => void;
    onToken?: (token: string) => void;
    onCitation?: (citation: CitationItem) => void;
    onBlocked?: (refusal: string) => void;
    onResult?: (result: QueryResponse) => void;
    onOffline?: (message: string) => void;
  }
): Promise<void> {
  let res: Response;
  try {
    res = await fetch(`${API_BASE_URL}/api/v1/query/stream`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        query: params.query,
        thread_id: params.threadId,
        options: {
          source_scope: params.sourceScope || [],
          include_adversarial: Boolean(params.includeAdversarial),
          bypass_cache: Boolean(params.bypassCache),
        },
      }),
    });
  } catch (err) {
    handlers.onOffline?.(err instanceof Error ? err.message : "Backend server unreachable.");
    return;
  }

  if (!res.ok || !res.body) {
    handlers.onOffline?.(`Stream error (HTTP ${res.status}).`);
    return;
  }

  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });

    let boundary = buffer.indexOf("\n\n");
    while (boundary !== -1) {
      const frame = buffer.slice(0, boundary);
      buffer = buffer.slice(boundary + 2);

      let eventName = "message";
      const dataLines: string[] = [];
      for (const line of frame.split("\n")) {
        if (line.startsWith("event:")) eventName = line.slice(6).trim();
        if (line.startsWith("data:")) dataLines.push(line.slice(5).trim());
      }
      if (dataLines.length === 0) {
        boundary = buffer.indexOf("\n\n");
        continue;
      }

      try {
        const payload = JSON.parse(dataLines.join("\n")) as Record<string, unknown>;
        if (eventName === "node_complete" && typeof payload.node === "string") {
          handlers.onNode?.(payload.node);
        } else if (eventName === "token_stream" && typeof payload.token === "string") {
          handlers.onToken?.(payload.token);
        } else if (eventName === "citation_verified" && payload.citation) {
          handlers.onCitation?.(payload.citation as CitationItem);
        } else if (eventName === "security_violation") {
          handlers.onBlocked?.(
            String(payload.refusal_response || "Request blocked by security guardrails.")
          );
        } else if (eventName === "stream_result") {
          handlers.onResult?.(payload as unknown as QueryResponse);
        }
      } catch {
        // Ignore malformed partial frame
      }
      boundary = buffer.indexOf("\n\n");
    }
  }
}
