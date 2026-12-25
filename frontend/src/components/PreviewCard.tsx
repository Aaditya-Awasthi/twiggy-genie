"use client";

import { useEffect, useState } from "react";
import { AlertTriangle, Clock, MapPin, PenLine, ShieldCheck, Sparkles } from "lucide-react";
import { rupees } from "@/lib/format";
import { readableWarnings } from "@/lib/friendly";
import type { Preview } from "@/lib/types";
import { VegDot } from "./VegDot";

function useCountdown(expiresAt: string): number {
  const [left, setLeft] = useState(() => Math.max(0, Math.floor((Date.parse(expiresAt) - Date.now()) / 1000)));
  useEffect(() => {
    const tick = () => setLeft(Math.max(0, Math.floor((Date.parse(expiresAt) - Date.now()) / 1000)));
    tick();
    const t = window.setInterval(tick, 1000);
    return () => window.clearInterval(t);
  }, [expiresAt]);
  return left;
}

/** The order "ticket". The confirm button sends the plain message "yes", exactly like typing it. */
export function PreviewCard({
  preview,
  active,
  busy,
  onAsk,
}: {
  preview: Preview;
  active: boolean;
  busy: boolean;
  onAsk: (text: string) => void;
}) {
  const left = useCountdown(preview.expires_at);
  const expired = left <= 0;
  const usable = active && !expired;
  const pct = preview.budget > 0 ? Math.min(100, Math.round((preview.total / preview.budget) * 100)) : 0;
  const mm = String(Math.floor(left / 60)).padStart(1, "0");
  const ss = String(left % 60).padStart(2, "0");

  return (
    <div className={`animate-rise relative ${usable ? "" : "opacity-75"}`}>
      <div className="glass relative overflow-hidden rounded-3xl">
        <div className="absolute inset-x-0 top-0 h-1 bg-[repeating-linear-gradient(135deg,#ee4455_0_12px,#fff_12px_24px,#25a56b_24px_36px,#fff_36px_48px)]" />
        <div className="flex items-start justify-between gap-3 px-4 pb-2 pt-5">
          <div className="min-w-0">
            <div className="flex items-center gap-1.5 text-[10px] font-bold uppercase tracking-[0.18em] text-gold-300">
              <Sparkles size={12} /> Order preview
            </div>
            <h4 className="truncate font-display text-lg font-semibold text-frost-50">{preview.restaurant.name}</h4>
          </div>
          <div className="text-right">
            <div className="font-display text-2xl font-semibold text-gold-300">{rupees(preview.total)}</div>
            <div className="flex items-center justify-end gap-1 text-xs text-frost-200">
              <Clock size={12} /> ~{preview.eta_minutes} min
            </div>
          </div>
        </div>

        <ul className="mx-4 space-y-1.5 border-y border-dashed border-white/20 py-3 text-sm">
          {preview.items.map((it) => (
            <li key={it.dish_id} className="flex items-center gap-2">
              <VegDot type={it.veg_type} />
              <span className="min-w-0 flex-1 truncate text-frost-100">
                {it.quantity} × {it.name}
              </span>
              <span className="shrink-0 text-frost-300">{rupees(it.line_total)}</span>
            </li>
          ))}
        </ul>

        <div className="space-y-2.5 px-4 py-3">
          <div className="flex items-center gap-1.5 text-xs text-frost-300/90">
            <MapPin size={12} className="shrink-0" />
            <span className="truncate">
              Delivering to {preview.address.line1}, {preview.address.city}
            </span>
          </div>

          <div>
            <div className="mb-1 flex justify-between text-[11px] font-semibold text-frost-300/90">
              <span>Your budget</span>
              <span className={preview.over_budget ? "text-berry-400" : ""}>
                {rupees(preview.total)} of {rupees(preview.budget)}
              </span>
            </div>
            <div className="h-1.5 overflow-hidden rounded-full bg-white/10">
              <div
                className={`h-full rounded-full transition-all duration-700 ${
                  preview.over_budget ? "bg-berry-500" : "bg-gradient-to-r from-holly-500 to-gold-400"
                }`}
                style={{ width: `${pct}%` }}
              />
            </div>
          </div>

          {preview.over_budget && (
            <div className="flex items-start gap-2 rounded-xl border border-berry-500/40 bg-berry-500/10 px-3 py-2 text-xs text-berry-400">
              <AlertTriangle size={14} className="mt-0.5 shrink-0" />
              <span>
                This is {rupees(preview.total - preview.budget)} over your {rupees(preview.budget)} budget. You can still
                say yes, or change something.
              </span>
            </div>
          )}
          {readableWarnings(preview.warnings).map((w) => (
            <div
              key={w}
              className="flex items-start gap-2 rounded-xl border border-gold-400/30 bg-gold-400/10 px-3 py-2 text-xs text-gold-200"
            >
              <AlertTriangle size={14} className="mt-0.5 shrink-0" />
              <span>{w}</span>
            </div>
          ))}
          {preview.needs_total_reconfirmation && (
            <p className="text-xs text-frost-300/90">
              This is above ₹2,000, so I will ask you to confirm the total once more before placing it.
            </p>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-2 border-t border-white/10 bg-black/20 px-4 py-3">
          {usable ? (
            <>
              <button
                type="button"
                disabled={busy}
                onClick={() => onAsk("yes")}
                className="btn-gold focus-ring"
              >
                <ShieldCheck size={16} /> Yes, place my order
              </button>
              <button
                type="button"
                disabled={busy}
                onClick={() => onAsk("I want to change something")}
                className="btn-ghost focus-ring"
              >
                <PenLine size={14} /> Change something
              </button>
              <span className="ml-auto text-[11px] font-semibold text-frost-300/80">
                Valid for {mm}:{ss}
              </span>
            </>
          ) : (
            <span className="text-xs font-semibold text-frost-300/80">
              {expired && active ? "This preview expired. Ask Genie for a fresh one." : "This preview is no longer active."}
            </span>
          )}
        </div>
      </div>
    </div>
  );
}
