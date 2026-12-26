"use client";

import { useEffect, useRef } from "react";

/**
 * Lightweight 60fps interactive 3D warm-terracotta/alabaster wireframe orb.
 * Tracks subtle pointer movement and honors `prefers-reduced-motion`.
 */
export function HeroOrb3D() {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    const prefersReduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const size = 148;
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    canvas.width = size * dpr;
    canvas.height = size * dpr;
    ctx.scale(dpr, dpr);

    // Fibonacci sphere points
    const count = 96;
    const points: Array<{ x: number; y: number; z: number }> = [];
    const goldenAngle = Math.PI * (3 - Math.sqrt(5));
    for (let i = 0; i < count; i++) {
      const y = 1 - (i / (count - 1)) * 2;
      const radiusAtY = Math.sqrt(Math.max(0, 1 - y * y));
      const theta = goldenAngle * i;
      points.push({
        x: Math.cos(theta) * radiusAtY,
        y,
        z: Math.sin(theta) * radiusAtY,
      });
    }

    let pointerX = 0;
    let pointerY = 0;
    const onMove = (e: MouseEvent) => {
      const rect = canvas.getBoundingClientRect();
      pointerX = ((e.clientX - (rect.left + rect.width / 2)) / window.innerWidth) * 0.9;
      pointerY = ((e.clientY - (rect.top + rect.height / 2)) / window.innerHeight) * 0.9;
    };
    window.addEventListener("mousemove", onMove, { passive: true });

    let angleY = 0.4;
    let angleX = 0.25;
    let rafId = 0;

    const draw = () => {
      ctx.clearRect(0, 0, size, size);
      const cx = size / 2;
      const cy = size / 2;
      const radius = 50;

      // Soft warm alabaster / terracotta aura
      const grad = ctx.createRadialGradient(cx - 10, cy - 12, 8, cx, cy, 62);
      grad.addColorStop(0, "rgba(255, 247, 237, 0.95)");
      grad.addColorStop(0.6, "rgba(194, 65, 12, 0.08)");
      grad.addColorStop(1, "rgba(250, 249, 246, 0)");
      ctx.fillStyle = grad;
      ctx.beginPath();
      ctx.arc(cx, cy, 62, 0, Math.PI * 2);
      ctx.fill();

      const cosY = Math.cos(angleY + pointerX);
      const sinY = Math.sin(angleY + pointerX);
      const cosX = Math.cos(angleX + pointerY);
      const sinX = Math.sin(angleX + pointerY);

      const projected = points.map((p) => {
        const x1 = p.x * cosY - p.z * sinY;
        const z1 = p.x * sinY + p.z * cosY;
        const y2 = p.y * cosX - z1 * sinX;
        const z2 = p.y * sinX + z1 * cosX;
        const scale = 1 / (2.6 - z2 * 0.8);
        return {
          x: cx + x1 * radius * scale * 2.3,
          y: cy + y2 * radius * scale * 2.3,
          z: z2,
        };
      });

      // Subtle wireframe rings
      ctx.strokeStyle = "rgba(194, 65, 12, 0.14)";
      ctx.lineWidth = 0.8;
      for (let i = 0; i < projected.length; i++) {
        for (let j = i + 1; j < projected.length; j++) {
          const dx = projected[i].x - projected[j].x;
          const dy = projected[i].y - projected[j].y;
          const dist = dx * dx + dy * dy;
          if (dist < 280 && projected[i].z > -0.2 && projected[j].z > -0.2) {
            ctx.beginPath();
            ctx.moveTo(projected[i].x, projected[i].y);
            ctx.lineTo(projected[j].x, projected[j].y);
            ctx.stroke();
          }
        }
      }

      projected
        .sort((a, b) => a.z - b.z)
        .forEach((p, idx) => {
          const depth = (p.z + 1) / 2;
          const r = 1.1 + depth * 1.9;
          ctx.fillStyle =
            idx % 9 === 0
              ? `rgba(194, 65, 12, ${0.35 + depth * 0.6})`
              : `rgba(28, 25, 23, ${0.12 + depth * 0.45})`;
          ctx.beginPath();
          ctx.arc(p.x, p.y, r, 0, Math.PI * 2);
          ctx.fill();
        });

      if (!prefersReduced) {
        angleY += 0.0045;
        rafId = requestAnimationFrame(draw);
      }
    };

    draw();
    return () => {
      cancelAnimationFrame(rafId);
      window.removeEventListener("mousemove", onMove);
    };
  }, []);

  return (
    <canvas
      ref={canvasRef}
      style={{ width: 148, height: 148 }}
      className="mx-auto select-none"
      aria-label="Interactive Meridian RAG orbital emblem"
    />
  );
}
