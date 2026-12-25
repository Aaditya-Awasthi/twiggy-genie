"use client";

import { AnimatePresence, motion } from "framer-motion";
import { Clock, Minus, Plus, ShoppingBag, Trash2 } from "lucide-react";
import { rupees } from "@/lib/format";
import type { Cart, Profile } from "@/lib/types";
import { SnowGlobe } from "./Logo";
import { VegDot } from "./VegDot";

interface Props {
  cart: Cart | null;
  profile: Profile;
  disabled: boolean;
  onQuantity: (dishId: string, quantity: number) => void;
  onClear: () => void;
}

export function CartPanel({ cart, profile, disabled, onQuantity, onClear }: Props) {
  const items = cart?.items ?? [];
  const total = cart?.total ?? 0;
  const pct = Math.min(100, Math.round((total / Math.max(1, profile.budget)) * 100));
  const over = total > profile.budget;

  return (
    <section className="glass flex min-h-0 flex-1 flex-col overflow-hidden rounded-3xl" aria-label="Your cart">
      <header className="flex items-center justify-between px-5 pb-3 pt-4">
        <div className="flex items-center gap-2">
          <ShoppingBag size={18} className="text-gold-300" />
          <h2 className="font-display text-lg font-semibold text-frost-50">Your cart</h2>
          {items.length > 0 && (
            <span className="rounded-full bg-gold-400 px-2 py-0.5 text-[11px] font-extrabold text-night-950">
              {cart?.item_count}
            </span>
          )}
        </div>
        {items.length > 0 && (
          <button
            type="button"
            onClick={onClear}
            disabled={disabled}
            className="focus-ring flex items-center gap-1 rounded-full px-2 py-1 text-xs font-semibold text-frost-300 transition hover:bg-white/10 hover:text-berry-400 disabled:opacity-40"
          >
            <Trash2 size={12} /> Clear
          </button>
        )}
      </header>

      {items.length === 0 ? (
        <div className="flex flex-1 flex-col items-center justify-center px-6 pb-8 text-center">
          <SnowGlobe size={64} className="opacity-80" />
          <p className="mt-3 font-display text-base text-frost-100">Nothing here yet</p>
          <p className="mt-1 text-sm text-frost-300/80">Ask Genie for something tasty and it will appear here.</p>
        </div>
      ) : (
        <>
          {cart?.restaurant && (
            <div className="mx-5 mb-2 flex items-center justify-between gap-2 rounded-xl bg-white/5 px-3 py-2 text-sm">
              <span className="min-w-0 truncate font-semibold text-frost-100">{cart.restaurant.name}</span>
              {cart.eta_minutes != null && (
                <span className="flex shrink-0 items-center gap-1 text-xs text-frost-300">
                  <Clock size={12} />~{cart.eta_minutes} min
                </span>
              )}
            </div>
          )}
          <ul className="scroll-thin min-h-0 flex-1 space-y-1 overflow-y-auto px-3">
            <AnimatePresence initial={false}>
              {items.map((it) => (
                <motion.li
                  key={it.dish_id}
                  layout
                  initial={{ opacity: 0, x: 24, scale: 0.96 }}
                  animate={{ opacity: 1, x: 0, scale: 1 }}
                  exit={{ opacity: 0, x: -24, height: 0 }}
                  transition={{ type: "spring", stiffness: 420, damping: 34 }}
                  className="flex items-center gap-2.5 rounded-2xl px-2 py-2 hover:bg-white/5"
                >
                  <VegDot type={it.veg_type} />
                  <div className="min-w-0 flex-1">
                    <div className="truncate text-sm font-semibold text-frost-100">{it.name}</div>
                    <div className="text-xs text-frost-300/80">{rupees(it.unit_price)} each</div>
                  </div>
                  <div className="flex items-center gap-1 rounded-full bg-white/10 p-0.5">
                    <button
                      type="button"
                      disabled={disabled}
                      onClick={() => onQuantity(it.dish_id, it.quantity - 1)}
                      aria-label={`Remove one ${it.name}`}
                      className="focus-ring flex h-6 w-6 items-center justify-center rounded-full text-frost-100 transition hover:bg-white/15 disabled:opacity-40"
                    >
                      <Minus size={12} />
                    </button>
                    <span className="w-5 text-center text-sm font-bold tabular-nums">{it.quantity}</span>
                    <button
                      type="button"
                      disabled={disabled}
                      onClick={() => onQuantity(it.dish_id, it.quantity + 1)}
                      aria-label={`Add one more ${it.name}`}
                      className="focus-ring flex h-6 w-6 items-center justify-center rounded-full text-frost-100 transition hover:bg-white/15 disabled:opacity-40"
                    >
                      <Plus size={12} />
                    </button>
                  </div>
                  <div className="w-14 text-right text-sm font-bold tabular-nums text-gold-300">
                    {rupees(it.line_total)}
                  </div>
                </motion.li>
              ))}
            </AnimatePresence>
          </ul>
        </>
      )}

      <footer className="border-t border-white/10 bg-black/20 px-5 py-3">
        <div className="mb-1 flex items-baseline justify-between">
          <span className="text-sm font-semibold text-frost-200">Total</span>
          <motion.span
            key={total}
            initial={{ scale: 1.25, color: "#ffffff" }}
            animate={{ scale: 1, color: over ? "#ff6b76" : "#f9d778" }}
            className="font-display text-2xl font-semibold tabular-nums"
          >
            {rupees(total)}
          </motion.span>
        </div>
        <div className="h-1.5 overflow-hidden rounded-full bg-white/10">
          <div
            className={`h-full rounded-full transition-all duration-700 ${
              over ? "bg-berry-500" : "bg-gradient-to-r from-holly-500 to-gold-400"
            }`}
            style={{ width: `${pct}%` }}
          />
        </div>
        <div className="mt-1 text-[11px] text-frost-300/80">
          {over ? "Over your " : "Budget "}
          {rupees(profile.budget)}
          {over ? " budget" : ""}
        </div>
      </footer>
    </section>
  );
}
