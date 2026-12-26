"use client";

import { useEffect, useRef, useState } from "react";

import { type VectorPoint3D, fetchVectorCloud } from "@/lib/api";

const FALLBACK_NODES: VectorPoint3D[] = [
  { id: "QUERY", label: "Query: Apollo blockers", source: "query", x: 0.05, y: 0.05, z: 0.1, is_top_match: true },
  { id: "JIRA-1042", label: "Postgres schema lock", source: "jira", x: 0.38, y: 0.28, z: 0.25, is_top_match: true },
  { id: "JIRA-1048", label: "Auth cache OOM leak", source: "jira", x: 0.56, y: -0.14, z: 0.2, is_top_match: true },
  { id: "GMAIL-892", label: "DBA sync 16:00 UTC", source: "gmail", x: -0.32, y: 0.32, z: 0.35, is_top_match: true },
  { id: "NOTION-08", label: "Q4 $18.5k/mo cap", source: "notion", x: -0.24, y: -0.52, z: 0.3, is_top_match: true },
];

const COLOR_MAP: Record<VectorPoint3D["source"], string> = {
  query: "#C2410C",
  jira: "#0052CC",
  gmail: "#EA4335",
  notion: "#1C1917",
  upload: "#7C3AED",
};

export function VectorSpace3D() {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const rotationRef = useRef({ yaw: 0.5, pitch: 0.25 });
  const dragRef = useRef<{ active: boolean; x: number; y: number }>({ active: false, x: 0, y: 0 });
  const [nodes, setNodes] = useState<VectorPoint3D[]>(FALLBACK_NODES);
  const [liveMode, setLiveMode] = useState(false);
  const [query, setQuery] = useState("Apollo Postgres lock blockers");
  const [hovered, setHovered] = useState<VectorPoint3D | null>(null);
  const projectedRef = useRef<Array<{ node: VectorPoint3D; sx: number; sy: number }>>([]);

  const loadVectors = async (q?: string) => {
    const res = await fetchVectorCloud(q);
    if (res && res.points.length > 0) {
      setNodes(res.points);
      setLiveMode(true);
    }
  };

  useEffect(() => {
    loadVectors("Apollo Postgres lock blockers");
  }, []);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    const prefersReduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const width = 680;
    const height = 310;
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    canvas.width = width * dpr;
    canvas.height = height * dpr;
    ctx.scale(dpr, dpr);

    let rafId = 0;
    const render = () => {
      ctx.clearRect(0, 0, width, height);
      const cx = width / 2;
      const cy = height / 2;
      const scaleBase = 175;

      const cosY = Math.cos(rotationRef.current.yaw);
      const sinY = Math.sin(rotationRef.current.yaw);
      const cosX = Math.cos(rotationRef.current.pitch);
      const sinX = Math.sin(rotationRef.current.pitch);

      const projected = nodes.map((node) => {
        const x1 = node.x * cosY - node.z * sinY;
        const z1 = node.x * sinY + node.z * cosY;
        const y2 = node.y * cosX - z1 * sinX;
        const z2 = node.y * sinX + z1 * cosX;
        const perspective = 2.4 / (3.0 - z2);
        return {
          node,
          sx: cx + x1 * scaleBase * perspective,
          sy: cy + y2 * scaleBase * perspective,
          z: z2,
          r: node.source === "query" ? 7.5 : node.is_top_match ? 5.6 : 4.0,
        };
      });
      projectedRef.current = projected;

      // Subtle reference ellipse
      ctx.strokeStyle = "#E7E5E0";
      ctx.lineWidth = 1;
      ctx.beginPath();
      ctx.ellipse(cx, cy, 200, 78, 0, 0, Math.PI * 2);
      ctx.stroke();

      // Connect Query node to real Top-K FlashRank matches
      const queryPt = projected.find((p) => p.node.source === "query");
      if (queryPt) {
        ctx.strokeStyle = "rgba(194, 65, 12, 0.30)";
        ctx.setLineDash([4, 4]);
        projected.forEach((p) => {
          if (p.node.source !== "query" && p.node.is_top_match) {
            ctx.beginPath();
            ctx.moveTo(queryPt.sx, queryPt.sy);
            ctx.lineTo(p.sx, p.sy);
            ctx.stroke();
          }
        });
        ctx.setLineDash([]);
      }

      projected
        .sort((a, b) => a.z - b.z)
        .forEach((p) => {
          ctx.fillStyle = COLOR_MAP[p.node.source];
          ctx.beginPath();
          ctx.arc(p.sx, p.sy, p.r, 0, Math.PI * 2);
          ctx.fill();

          if (p.node.source === "query" || p.node.is_top_match || p.node.source === "upload") {
            ctx.fillStyle = "#57534E";
            ctx.font = "500 10.5px ui-monospace, monospace";
            ctx.fillText(p.node.id, p.sx + p.r + 5, p.sy + 3.5);
          }
        });

      if (!dragRef.current.active && !prefersReduced) {
        rotationRef.current.yaw += 0.0018;
      }
      rafId = requestAnimationFrame(render);
    };

    render();
    return () => cancelAnimationFrame(rafId);
  }, [nodes]);

  const handleMouseMove = (e: React.MouseEvent<HTMLCanvasElement>) => {
    const rect = e.currentTarget.getBoundingClientRect();
    const mx = ((e.clientX - rect.left) / rect.width) * 680;
    const my = ((e.clientY - rect.top) / rect.height) * 310;

    if (dragRef.current.active) {
      rotationRef.current.yaw += (e.clientX - dragRef.current.x) * 0.008;
      rotationRef.current.pitch += (e.clientY - dragRef.current.y) * 0.006;
      dragRef.current.x = e.clientX;
      dragRef.current.y = e.clientY;
    }

    const found = projectedRef.current.find((p) => Math.hypot(p.sx - mx, p.sy - my) < 14);
    setHovered(found?.node ?? null);
  };

  return (
    <div className="rounded-2xl border border-[#E7E5E0] bg-white p-6">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
        <div>
          <p className="text-[10.5px] font-medium uppercase tracking-[0.08em] text-[#57534E]">
            {liveMode
              ? `Live 3D ChromaDB Embedding Space (${nodes.length} Vectors · PCA)`
              : "3D Embedding Space (Static Preview — Start FastAPI)"}
          </p>
          <p className="text-[12.5px] text-[#57534E]">
            Real 384-dim FastEmbed vectors projected into 3D. Drag to rotate or project a new query.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-3 font-mono text-[11px] text-[#57534E]">
          <span className="inline-flex items-center gap-1.5"><span className="h-2 w-2 rounded-full bg-[#C2410C]" />Query</span>
          <span className="inline-flex items-center gap-1.5"><span className="h-2 w-2 rounded-full bg-[#0052CC]" />Jira</span>
          <span className="inline-flex items-center gap-1.5"><span className="h-2 w-2 rounded-full bg-[#EA4335]" />Gmail</span>
          <span className="inline-flex items-center gap-1.5"><span className="h-2 w-2 rounded-full bg-[#1C1917]" />Notion</span>
          <span className="inline-flex items-center gap-1.5"><span className="h-2 w-2 rounded-full bg-[#7C3AED]" />Uploaded</span>
        </div>
      </div>

      <form
        onSubmit={(e) => {
          e.preventDefault();
          loadVectors(query);
        }}
        className="mb-3 flex gap-2"
      >
        <input
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Project a query vector into ChromaDB space..."
          className="flex-1 rounded-lg border border-[#E7E5E0] bg-[#FAF9F6] px-3 py-1.5 text-[12.5px] text-[#1C1917] focus:border-[#C2410C] focus:outline-none"
        />
        <button
          type="submit"
          className="rounded-lg bg-[#F4F3EF] px-3 py-1.5 text-[12px] font-medium text-[#1C1917] transition-colors hover:bg-[#EAE7E0]"
        >
          Project
        </button>
      </form>

      <div className="relative flex justify-center rounded-xl bg-[#FAF9F6] p-2">
        <canvas
          ref={canvasRef}
          onMouseDown={(e) => {
            dragRef.current = { active: true, x: e.clientX, y: e.clientY };
          }}
          onMouseUp={() => {
            dragRef.current.active = false;
          }}
          onMouseLeave={() => {
            dragRef.current.active = false;
            setHovered(null);
          }}
          onMouseMove={handleMouseMove}
          className="w-full max-w-[680px] cursor-grab active:cursor-grabbing"
          style={{ height: 310 }}
        />
        {hovered ? (
          <div className="pointer-events-none absolute bottom-3 left-3 rounded-lg border border-[#E7E5E0] bg-white px-3 py-1.5 text-[11.5px] shadow-xs">
            <span className="font-mono font-medium text-[#1C1917]">{hovered.id}</span>
            <span className="ml-2 text-[#57534E]">{hovered.label}</span>
          </div>
        ) : null}
      </div>
    </div>
  );
}
