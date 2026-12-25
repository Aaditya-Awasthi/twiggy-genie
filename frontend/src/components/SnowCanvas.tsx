"use client";

import { useEffect, useRef } from "react";

interface Flake {
  x: number;
  y: number;
  r: number; // radius
  speed: number;
  phase: number;
  sway: number;
  alpha: number;
  crystal: boolean;
  spin: number;
  angle: number;
}

/**
 * Falling snow on a canvas. Three things make it feel alive:
 *  - depth: big flakes fall faster and drift more than tiny ones,
 *  - wind: a slow gust that changes over time, nudged by where the pointer is,
 *  - shape: the largest flakes are drawn as little six-armed crystals.
 * `front` draws a few large, soft flakes ABOVE the interface for parallax.
 */
export function SnowCanvas({ count = 150, front = false }: { count?: number; front?: boolean }) {
  const ref = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    const canvas = ref.current;
    const ctx = canvas?.getContext("2d");
    if (!canvas || !ctx) return;

    const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    let w = 0;
    let h = 0;
    let raf = 0;
    let pointerWind = 0;
    let flakes: Flake[] = [];

    const make = (anywhere: boolean): Flake => {
      const depth = Math.random();
      const r = front ? 3.5 + depth * 5 : 0.7 + depth * depth * 3;
      return {
        x: Math.random() * w,
        y: anywhere ? Math.random() * h : -r * 2 - Math.random() * 60,
        r,
        speed: (front ? 0.5 : 0.35) + depth * (front ? 0.9 : 1.2),
        phase: Math.random() * Math.PI * 2,
        sway: 0.25 + Math.random() * 0.9,
        alpha: front ? 0.28 + depth * 0.3 : 0.4 + depth * 0.55,
        crystal: !front && r > 2.3,
        spin: (Math.random() - 0.5) * 0.02,
        angle: Math.random() * Math.PI,
      };
    };

    const resize = () => {
      w = window.innerWidth;
      h = window.innerHeight;
      canvas.width = Math.floor(w * dpr);
      canvas.height = Math.floor(h * dpr);
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      const target = reduce ? Math.floor(count / 3) : count;
      const scaled = Math.max(8, Math.round(target * Math.min(1, (w * h) / (1440 * 900))));
      flakes = Array.from({ length: scaled }, () => make(true));
    };

    const drawFlake = (f: Flake) => {
      ctx.globalAlpha = f.alpha;
      if (f.crystal) {
        ctx.save();
        ctx.translate(f.x, f.y);
        ctx.rotate(f.angle);
        ctx.strokeStyle = "#eaf4ff";
        ctx.lineWidth = Math.max(0.6, f.r * 0.22);
        ctx.lineCap = "round";
        ctx.beginPath();
        for (let i = 0; i < 3; i++) {
          const a = (i * Math.PI) / 3;
          const dx = Math.cos(a) * f.r * 1.6;
          const dy = Math.sin(a) * f.r * 1.6;
          ctx.moveTo(-dx, -dy);
          ctx.lineTo(dx, dy);
        }
        ctx.stroke();
        ctx.restore();
      } else {
        const g = ctx.createRadialGradient(f.x, f.y, 0, f.x, f.y, f.r);
        g.addColorStop(0, "rgba(255,255,255,1)");
        g.addColorStop(front ? 0.35 : 0.6, "rgba(235,245,255,0.9)");
        g.addColorStop(1, "rgba(235,245,255,0)");
        ctx.fillStyle = g;
        ctx.beginPath();
        ctx.arc(f.x, f.y, f.r, 0, Math.PI * 2);
        ctx.fill();
      }
    };

    const frame = (t: number) => {
      ctx.clearRect(0, 0, w, h);
      const gust = Math.sin(t / 5200) * 0.55 + Math.sin(t / 1900) * 0.25 + pointerWind;
      for (const f of flakes) {
        f.phase += 0.012 * f.sway;
        f.y += f.speed;
        f.x += Math.sin(f.phase) * f.sway * 0.45 + gust * (0.35 + f.r * 0.12);
        f.angle += f.spin;
        if (f.y - f.r > h || f.x < -20 || f.x > w + 20) {
          if (f.y - f.r > h) {
            Object.assign(f, make(false));
          } else {
            f.x = f.x < 0 ? w + 10 : -10;
          }
        }
        drawFlake(f);
      }
      ctx.globalAlpha = 1;
      raf = requestAnimationFrame(frame);
    };

    const onPointer = (e: PointerEvent) => {
      pointerWind = (e.clientX / Math.max(w, 1) - 0.5) * 0.9;
    };
    const onVisibility = () => {
      cancelAnimationFrame(raf);
      if (!document.hidden && !reduce) raf = requestAnimationFrame(frame);
    };

    resize();
    if (reduce) {
      flakes.forEach(drawFlake);
    } else {
      raf = requestAnimationFrame(frame);
    }
    window.addEventListener("resize", resize);
    window.addEventListener("pointermove", onPointer, { passive: true });
    document.addEventListener("visibilitychange", onVisibility);
    return () => {
      cancelAnimationFrame(raf);
      window.removeEventListener("resize", resize);
      window.removeEventListener("pointermove", onPointer);
      document.removeEventListener("visibilitychange", onVisibility);
    };
  }, [count, front]);

  return (
    <canvas
      ref={ref}
      aria-hidden
      className="pointer-events-none fixed inset-0 h-full w-full"
      style={{ zIndex: front ? 45 : 1, filter: front ? "blur(1.5px)" : undefined }}
    />
  );
}
