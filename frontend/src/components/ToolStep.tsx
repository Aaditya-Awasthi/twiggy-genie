"use client";

import {
  Check,
  ClipboardCheck,
  Loader2,
  Lock,
  Search,
  ShoppingBasket,
  ShoppingCart,
  Truck,
  UtensilsCrossed,
  Wrench,
  X,
  XCircle,
  type LucideIcon,
} from "lucide-react";
import { rupees } from "@/lib/format";
import { friendlyToolMessage } from "@/lib/friendly";
import type { Part } from "@/hooks/useChat";

type ToolPart = Extract<Part, { type: "tool" }>;

const META: Record<string, { icon: LucideIcon; running: string; done: string }> = {
  search_restaurants: { icon: Search, running: "Searching restaurants", done: "Searched restaurants" },
  get_menu: { icon: UtensilsCrossed, running: "Reading the menu", done: "Read the menu" },
  add_to_cart: { icon: ShoppingBasket, running: "Adding to your cart", done: "Added to your cart" },
  view_cart: { icon: ShoppingCart, running: "Checking your cart", done: "Checked your cart" },
  preview_order: { icon: ClipboardCheck, running: "Preparing your order preview", done: "Prepared your order preview" },
  place_order: { icon: Truck, running: "Placing your order", done: "Placed your order" },
  track_order: { icon: Truck, running: "Checking your order", done: "Checked your order" },
  cancel_order: { icon: XCircle, running: "Cancelling your order", done: "Cancelled your order" },
};

/** One short, human line about what the tool was asked. */
function summarize(name: string, args: Record<string, unknown>): string {
  const bits: string[] = [];
  const s = (k: string) => (typeof args[k] === "string" && args[k] ? String(args[k]) : null);
  const n = (k: string) => (typeof args[k] === "number" ? (args[k] as number) : null);
  if (name === "search_restaurants") {
    for (const k of ["query", "cuisine", "diet", "city"]) {
      const v = s(k);
      if (v) bits.push(v);
    }
    const max = n("max_price");
    if (max) bits.push(`≤ ${rupees(max)}`);
  } else if (name === "get_menu") {
    const v = s("restaurant_id");
    if (v) bits.push(v);
  } else if (name === "add_to_cart") {
    const v = s("dish_id");
    if (v) bits.push(v);
    const q = n("quantity");
    if (q && q > 1) bits.push(`× ${q}`);
  } else if (name === "place_order") {
    bits.push("with confirmation id");
  } else if (name === "track_order" || name === "cancel_order") {
    const v = s("order_id");
    if (v) bits.push(v);
  }
  return bits.join(" · ");
}

export function ToolStep({ part, count = 1 }: { part: ToolPart; count?: number }) {
  const meta = META[part.name] ?? { icon: Wrench, running: part.name, done: part.name };
  const Icon = meta.icon;
  const summary = summarize(part.name, part.args);

  const tone =
    part.status === "ok"
      ? "border-holly-500/30"
      : part.status === "blocked"
        ? "border-gold-400/50"
        : part.status === "error"
          ? "border-berry-500/40"
          : "border-white/15";

  return (
    <div className={`glass-soft overflow-hidden rounded-2xl border ${tone} animate-rise text-sm`}>
      <div className="flex items-center gap-3 px-3 py-2">
        <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-white/10 text-gold-300">
          <Icon size={15} />
        </span>
        <span className="min-w-0 flex-1">
          <span className="block truncate font-semibold text-frost-100">
            {part.status === "running" ? meta.running : part.status === "blocked" ? "Waiting for your go-ahead" : meta.done}
            {count > 1 && <span className="ml-1.5 text-xs font-bold text-gold-300">× {count}</span>}
            {part.status === "running" && <span className="animate-caret">…</span>}
          </span>
          {summary && <span className="block truncate text-xs text-frost-300/80">{summary}</span>}
        </span>
        <span className="flex shrink-0 items-center gap-2 text-xs">
          {part.ms !== undefined && <span className="text-frost-300/70">{(part.ms / 1000).toFixed(1)}s</span>}
          {part.status === "running" && <Loader2 size={15} className="animate-spin text-gold-300" />}
          {part.status === "ok" && <Check size={15} className="text-holly-300" />}
          {part.status === "blocked" && (
            <span className="flex items-center gap-1 font-bold text-gold-300">
              <Lock size={13} /> Waiting for you
            </span>
          )}
          {part.status === "error" && <X size={15} className="text-berry-400" />}
        </span>
      </div>

      {part.status === "blocked" && (
        <p className="border-t border-gold-400/20 bg-gold-400/10 px-3 py-2 text-xs text-gold-200">
          {friendlyToolMessage(part.error)}
        </p>
      )}
      {part.status === "error" && (
        <p className="border-t border-berry-500/20 bg-berry-500/10 px-3 py-2 text-xs text-berry-400">
          {friendlyToolMessage(part.error)}
        </p>
      )}
    </div>
  );
}
