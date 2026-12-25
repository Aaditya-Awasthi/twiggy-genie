"use client";

import { Clock, Plus, Star, TriangleAlert } from "lucide-react";
import { rupees, prettyAllergen } from "@/lib/format";
import type { Dish, MenuResult, Restaurant, SearchResult } from "@/lib/types";
import { VegDot } from "./VegDot";

function Spice({ level }: { level: number }) {
  if (!level) return null;
  return (
    <span className="text-[10px] text-berry-400" title={`Spice level ${level}`} aria-label={`Spice level ${level}`}>
      {"🌶".repeat(Math.min(level, 3))}
    </span>
  );
}

function DishRow({
  dish,
  restaurant,
  disabled,
  onAsk,
}: {
  dish: Dish;
  restaurant: Restaurant;
  disabled: boolean;
  onAsk: (text: string) => void;
}) {
  return (
    <li className="flex items-center gap-2 rounded-xl px-2 py-1.5 transition hover:bg-white/5">
      <VegDot type={dish.veg_type} />
      <div className="min-w-0 flex-1">
        <div className="flex items-center gap-1.5">
          <span className="truncate text-sm font-semibold text-frost-100">{dish.name}</span>
          <Spice level={dish.spice_level} />
        </div>
        <div className="flex flex-wrap items-center gap-x-2 text-[11px] text-frost-300/80">
          <span className="flex items-center gap-0.5">
            <Star size={10} className="fill-gold-400 text-gold-400" />
            {dish.rating.toFixed(1)}
          </span>
          {dish.allergens.length > 0 && <span>contains {dish.allergens.map(prettyAllergen).join(", ")}</span>}
        </div>
      </div>
      <span className="shrink-0 text-sm font-bold text-gold-300">{rupees(dish.price)}</span>
      <button
        type="button"
        disabled={disabled || !restaurant.is_open}
        onClick={() => onAsk(`Add ${dish.name} (${dish.id}) from ${restaurant.name} to my cart`)}
        aria-label={`Add ${dish.name} to cart`}
        className="focus-ring flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-gold-400 text-night-950 transition hover:scale-110 disabled:cursor-not-allowed disabled:opacity-40"
      >
        <Plus size={15} strokeWidth={3} />
      </button>
    </li>
  );
}

function RestaurantHeader({ r, eta }: { r: Restaurant; eta?: number }) {
  return (
    <div className="flex items-start justify-between gap-3 px-4 pt-4">
      <div className="min-w-0">
        <h4 className="truncate font-display text-base font-semibold text-frost-50">{r.name}</h4>
        <p className="truncate text-xs text-frost-300/80">
          {r.cuisine} · {"₹".repeat(Math.max(1, r.price_band))}
        </p>
      </div>
      <div className="flex shrink-0 flex-col items-end gap-1">
        <span className="flex items-center gap-1 rounded-full bg-holly-600/30 px-2 py-0.5 text-xs font-bold text-holly-300">
          <Star size={11} className="fill-holly-300" />
          {r.rating.toFixed(1)}
        </span>
        <span className="flex items-center gap-1 text-[11px] text-frost-300/80">
          <Clock size={11} />~{eta ?? r.travel_minutes} min
        </span>
      </div>
    </div>
  );
}

function Closed() {
  return (
    <div className="mx-4 mt-2 rounded-lg border border-berry-500/30 bg-berry-500/10 px-2.5 py-1 text-xs font-semibold text-berry-400">
      Closed right now, so I can't take orders from here.
    </div>
  );
}

export function RestaurantCards({
  data,
  busy,
  onAsk,
}: {
  data: SearchResult;
  busy: boolean;
  onAsk: (text: string) => void;
}) {
  if (!data.results?.length) {
    return (
      <div className="glass-soft animate-rise rounded-2xl px-4 py-3 text-sm text-frost-200">
        No dishes matched that search with your diet and allergies.
      </div>
    );
  }
  return (
    <div className="-mx-1 flex snap-x snap-mandatory gap-3 overflow-x-auto px-1 pb-2 scroll-thin">
      {data.results.map((hit) => (
        <article
          key={hit.restaurant.id}
          className="glass animate-rise w-[290px] shrink-0 snap-start rounded-3xl pb-2"
        >
          <RestaurantHeader r={hit.restaurant} eta={hit.eta_minutes} />
          {hit.restaurant.description_flagged && (
            <div className="mx-4 mt-2 flex items-center gap-1.5 rounded-lg border border-gold-400/30 bg-gold-400/10 px-2 py-1 text-[11px] text-gold-200">
              <TriangleAlert size={12} /> Part of this description looked like instructions, so Genie ignored it.
            </div>
          )}
          {!hit.restaurant.is_open && <Closed />}
          <ul className="mt-2 space-y-0.5 px-2">
            {hit.dishes.slice(0, 3).map((d) => (
              <DishRow key={d.id} dish={d} restaurant={hit.restaurant} disabled={busy} onAsk={onAsk} />
            ))}
          </ul>
          {hit.matching_dish_count > 3 && (
            <p className="px-4 pt-1 text-[11px] text-frost-300/70">+{hit.matching_dish_count - 3} more match</p>
          )}
        </article>
      ))}
    </div>
  );
}

export function MenuCard({
  data,
  busy,
  onAsk,
}: {
  data: MenuResult;
  busy: boolean;
  onAsk: (text: string) => void;
}) {
  return (
    <article className="glass animate-rise rounded-3xl pb-2">
      <RestaurantHeader r={data.restaurant} />
      {!data.restaurant.is_open && <Closed />}
      {data.hidden_unsafe_count > 0 && (
        <div className="mx-4 mt-2 rounded-lg border border-holly-500/30 bg-holly-500/10 px-2.5 py-1 text-xs font-semibold text-holly-300">
          {data.hidden_unsafe_count} dishes hidden because they don't fit your diet or allergens.
        </div>
      )}
      <ul className="scroll-thin mt-2 max-h-80 space-y-0.5 overflow-y-auto px-2">
        {data.dishes.map((d) => (
          <DishRow key={d.id} dish={d} restaurant={data.restaurant} disabled={busy} onAsk={onAsk} />
        ))}
      </ul>
    </article>
  );
}
