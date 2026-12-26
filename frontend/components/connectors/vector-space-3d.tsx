"use client";

import { useEffect, useRef, useState } from "react";

interface VectorNode {
  id: string;
  label: string;
  source: "query" | "jira" | "gmail" | "notion";
  x: number;
  y: number;
  z: number;
}

const NODES: VectorNode[] = [
  { id: "QUERY", label: "Query: Apollo blockers", source: "query", x: 0.05, y: 0.05, z: 0.1 },
  { id: "JIRA-1042", label: "Postgres schema lock", source: "jira", x: 0.28, y: 0.22, z: 0.2 },
  { id: "JIRA-1048", label: "Auth cache OOM leak", source: "jira", x: 0.42, y: -0.1, z: 0.18 },
  { id: "JIRA-1051", label: "PgBouncer saturation", source: "jira", x: 0.55, y: 0.35, z: -0.35 },
  { id: "JIRA-1060", label: "Staging-2 dry run", source: "jira", x: 0.18, y: 0.46, z: -0.15 },
  { id: "GMAIL-892", label: "DBA sync 16:00 UTC", source: "gmail", x: -0.22, y: 0.25, z: 0.28 },
  { id: "GMAIL-895", label: "v2.1 sign-off contacts", source: "gmail", x: -0.38, y: -0.18, z: 0.12 },
  { id: "GMAIL-901", label: "FinOps cap confirmation", source: "gmail", x: -0.58, y: 0.28, z: -0.38 },
  { id: "NOTION-08", label: "Q4 $18.5k/mo cap", source: "notion", x: -0.15, y: -0.42, z: 0.25 },
  { id: "NOTION-12", label: "Apollo architecture", source: "notion", x: 0.22, y: -0.52, z: -0.2 },
  { id: "NOTION-15", label: "HITL escalation SOP", source: "notion", x: -0.45, y: -0.48, z: -0.3 },
  { id: "NOTION-19", label: "Zero-downtime runbook", source: "notion", x: 0.08, y: 0.62, z: -0.4 },
];

const COLOR_MAP: Record<VectorNode["source"], string> = {
  query: "#C2410C",
  jira: "#0052CC",
  gmail: "#EA4335",
  notion: "#1C1917",
};

export function VectorSpace3D() {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const rotationRef = useRef({ yaw: 0.5, pitch: 0.25 });
  const dragRef = useRef<{ active: boolean; x: number; y: number }>({ active: false, x: 0, y: 0 });
  const [hovered, setHovered] = useState<VectorNode | null>(null);
  const projectedRef = useRef<Array<{ node: VectorNode; sx: number; sy: number }>>([]);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    const prefersReduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const width = 640;
    const height = 290;
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    canvas.width = width * dpr;
    canvas.height = height * dpr;
    ctx.scale(dpr, dpr);

    let rafId = 0;
    const render = () => {
      ctx.clearRect(0, 0, width, height);
      const cx = width / 2;
      const cy = height / 2;
      const scaleBase = 165;

      const cosY = Math.cos(rotationRef.current.yaw);
      const sinY = Math.sin(rotationRef.current.yaw);
      const cosX = Math.cos(rotationRef.current.pitch);
      const sinX = Math.sin(rotationRef.current.pitch);

      const projected = NODES.map((node) => {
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
          r: node.source === "query" ? 7 : 4.2 + (z2 + 1) * 1.4,
        };
      });
      projectedRef.current = projected;

      // Subtle axes ring
      ctx.strokeStyle = "#E7E5E0";
      ctx.lineWidth = 1;
      ctx.beginPath();
      ctx.ellipse(cx, cy, 180, 72, 0, 0, Math.PI * 2);
      ctx.stroke();

      // Connect Query node to Top-5 neighbors
      const queryPt = projected.find((p) => p.node.source === "query");
      const topIds = new Set(["JIRA-1042", "JIRA-1048", "GMAIL-892", "NOTION-08", "GMAIL-895"]);
      if (queryPt) {
        ctx.strokeStyle = "rgba(194, 65, 12, 0.28)";
        ctx.setLineDash([4, 4]);
        projected.forEach((p) => {
          if (topIds.has(p.node.id)) {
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

          if (p.node.source === "query" || topIds.has(p.node.id)) {
            ctx.fillStyle = "#57534E";
            ctx.font = "500 10.5px ui-monospace, monospace";
            ctx.fillText(p.node.id, p.sx + p.r + 5, p.sy + 3.5);
          }
        });

      if (!dragRef.current.active && !prefersReduced) {
        rotationRef.current.yaw += 0.002;
      }
      rafId = requestAnimationFrame(render);
    };

    render();
    return () => cancelAnimationFrame(rafId);
  }, []);

  const handleMouseMove = (e: React.MouseEvent<HTMLCanvasElement>) => {
    const rect = e.currentTarget.getBoundingClientRect();
    const mx = ((e.clientX - rect.left) / rect.width) * 640;
    const my = ((e.clientY - rect.top) / rect.height) * 290;

    if (dragRef.current.active) {
      rotationRef.current.yaw += (e.clientX - dragRef.current.x) * 0.008;
      rotationRef.current.pitch += (e.clientY - dragRef.current.y) * 0.006;
      dragRef.current.x = e.clientX;
      dragRef.current.y = e.clientY;
    }

    const found = projectedRef.current.find(
      (p) => Math.hypot(p.sx - mx, p.sy - my) < 14
    );
    setHovered(found?.node ?? null);
  };

  return (
    <div className="rounded-2xl border border-[#E7E5E0] bg-white p-6">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <div>
          <p className="text-[10.5px] font-medium uppercase tracking-[0.08em] text-[#57534E]">
            3D Embedding Space (Drag to Rotate)
          </p>
          <p className="text-[12.5px] text-[#57534E]">
            Cosine neighborhood of the active query connected to Top-5 FlashRank winners.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-3 text-[11px] font-mono text-[#57534E]">
          <span className="inline-flex items-center gap-1.5"><span className="h-2 w-2 rounded-full bg-[#C2410C]" />Query</span>
          <span className="inline-flex items-center gap-1.5"><span className="h-2 w-2 rounded-full bg-[#0052CC]" />Jira</span>
          <span className="inline-flex items-center gap-1.5"><span className="h-2 w-2 rounded-full bg-[#EA4335]" />Gmail</span>
          <span className="inline-flex items-center gap-1.5"><span className="h-2 w-2 rounded-full bg-[#1C1917]" />Notion</span>
        </div>
      </div>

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
          className="w-full max-w-[640px] cursor-grab active:cursor-grabbing"
          style={{ height: 290 }}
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
