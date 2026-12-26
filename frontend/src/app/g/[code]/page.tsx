"use client";

import { use, useCallback, useEffect, useState } from "react";
import { Check, Loader2, Plus, Search } from "lucide-react";
import { api } from "@/lib/api";
import { rupees } from "@/lib/format";
import type { GroupDish, GroupView } from "@/lib/types";
import { Backdrop } from "@/components/Backdrop";
import { SnowCanvas } from "@/components/SnowCanvas";
import { VegDot } from "@/components/VegDot";
import { inputClass } from "@/components/Modal";

/** The page a friend opens from the shared link. No account, no sign-in. */
export default function GroupPage({ params }: { params: Promise<{ code: string }> }) {
  const { code } = use(params);
  const [view, setView] = useState<GroupView | null>(null);
  const [missing, setMissing] = useState(false);
  const [name, setName] = useState("");
  const [query, setQuery] = useState("");
  const [dishes, setDishes] = useState<GroupDish[]>([]);
  const [added, setAdded] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    try {
      setName(window.localStorage.getItem("twiggy.guest.name") ?? "");
    } catch {
      /* ignore */
    }
  }, []);

  const refresh = useCallback(() => {
    api
      .group(code)
      .then(setView)
      .catch(() => setMissing(true));
  }, [code]);

  useEffect(() => {
    refresh();
    const timer = window.setInterval(() => !document.hidden && refresh(), 4000);
    return () => window.clearInterval(timer);
  }, [refresh]);

  useEffect(() => {
    const t = window.setTimeout(() => {
      api
        .groupDishes(code, query)
        .then((r) => setDishes(r.dishes))
        .catch(() => setDishes([]));
    }, 250);
    return () => window.clearTimeout(t);
  }, [code, query, view?.restaurant?.id]);

  const add = async (dish: GroupDish) => {
    const who = name.trim();
    if (!who) {
      setError("Type your name first so your friends know which dish is yours.");
      return;
    }
    setError(null);
    try {
      try {
        window.localStorage.setItem("twiggy.guest.name", who);
      } catch {
        /* ignore */
      }
      setView(await api.addGroupItem(code, who, dish.id));
      setAdded(dish.id);
      window.setTimeout(() => setAdded(null), 1500);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not add that.");
    }
  };

  return (
    <>
      <Backdrop />
      <SnowCanvas />
      <main className="scroll-thin relative z-20 mx-auto h-full max-w-xl overflow-y-auto px-4 pb-12 pt-16">
        <div className="glass rounded-[28px] p-5">
          <h1 className="font-display text-3xl font-semibold text-frost-50">
            {missing ? "This link is not valid" : view ? `${view.host_name}'s group order` : "Loading…"}
          </h1>
          {view && !missing && (
            <>
              <p className="mt-1 text-sm text-frost-200">
                Pick what you want. Only dishes that suit {view.host_name}'s diet and allergies are shown.
                {view.restaurant ? ` Everyone orders from ${view.restaurant.name}.` : ""}
              </p>
              {view.closed && (
                <p className="mt-3 rounded-2xl bg-gold-400/15 p-3 text-sm text-gold-200">
                  {view.host_name} has already checked out. Thanks for joining!
                </p>
              )}
              <label className="mt-4 block text-xs font-bold uppercase tracking-[0.16em] text-frost-300" htmlFor="guest">
                Your name
              </label>
              <input id="guest" value={name} onChange={(e) => setName(e.target.value)} maxLength={30} placeholder="e.g. Ravi" className={`${inputClass} mt-1`} />

              {!view.closed && (
                <>
                  <div className="relative mt-4">
                    <Search size={15} className="pointer-events-none absolute left-3.5 top-3.5 text-frost-300" />
                    <input
                      value={query}
                      onChange={(e) => setQuery(e.target.value)}
                      placeholder="Search dishes (biryani, dosa, paneer…)"
                      aria-label="Search dishes"
                      className={`${inputClass} !pl-9`}
                    />
                  </div>
                  <ul className="mt-3 space-y-2">
                    {dishes.map((d) => (
                      <li key={d.id} className="glass-soft flex items-center gap-3 rounded-2xl px-3 py-2.5">
                        <VegDot type={d.veg_type} />
                        <div className="min-w-0 flex-1">
                          <p className="truncate text-sm font-semibold text-frost-50">{d.name}</p>
                          <p className="truncate text-xs text-frost-300">{d.restaurant}</p>
                        </div>
                        <span className="text-sm text-frost-100">{rupees(d.price)}</span>
                        <button type="button" onClick={() => add(d)} aria-label={`Add ${d.name}`} className="btn-gold focus-ring !px-3 !py-1.5">
                          {added === d.id ? <Check size={14} /> : <Plus size={14} />}
                        </button>
                      </li>
                    ))}
                    {dishes.length === 0 && <li className="text-sm text-frost-300">No matching dishes.</li>}
                  </ul>
                </>
              )}
              {error && <p className="mt-3 text-sm text-berry-400">{error}</p>}

              <h2 className="mt-6 text-xs font-bold uppercase tracking-[0.16em] text-frost-300">In the basket</h2>
              <ul className="mt-2 space-y-1.5">
                {view.items.map((i) => (
                  <li key={i.id} className="flex justify-between gap-3 text-sm text-frost-50">
                    <span className="min-w-0 break-words">
                      <b>{i.guest_name}</b>: {i.quantity} × {i.dish_name}
                    </span>
                    <span className="shrink-0 text-frost-200">{rupees(i.line_total)}</span>
                  </li>
                ))}
                {view.items.length === 0 && <li className="text-sm text-frost-300">Nothing yet. Be the first!</li>}
              </ul>
              <div className="mt-3 flex justify-between border-t border-white/10 pt-3 font-display text-lg text-gold-300">
                <span>Total</span>
                <span>{rupees(view.total)}</span>
              </div>
            </>
          )}
          {!view && !missing && <Loader2 className="mt-4 animate-spin text-gold-300" />}
        </div>
      </main>
    </>
  );
}
