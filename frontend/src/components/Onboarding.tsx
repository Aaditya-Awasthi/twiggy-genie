"use client";

import { useState } from "react";
import { motion } from "framer-motion";
import { Check, Loader2, ShieldCheck, Sparkles } from "lucide-react";
import { api } from "@/lib/api";
import { rupees } from "@/lib/format";
import { ALLERGENS, CITIES, DIETS, type Diet, type Profile } from "@/lib/types";
import { SnowGlobe } from "./Logo";

export function Onboarding({ onReady }: { onReady: (token: string, profile: Profile) => void }) {
  const [diet, setDiet] = useState<Diet>("veg");
  const [allergens, setAllergens] = useState<string[]>([]);
  const [city, setCity] = useState<string>("Hyderabad");
  const [budget, setBudget] = useState(500);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const toggle = (a: string) =>
    setAllergens((all) => (all.includes(a) ? all.filter((x) => x !== a) : [...all, a]));

  const start = async () => {
    setLoading(true);
    setError(null);
    const profile: Profile = { diet, allergens, city, budget };
    try {
      const token = await api.guest(profile);
      onReady(token, profile);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not start. Please try again.");
      setLoading(false);
    }
  };

  return (
    <main className="scroll-thin relative z-20 flex h-full items-start justify-center overflow-y-auto px-4 pb-10 pt-20 sm:items-center sm:pt-16">
      <motion.div
        initial={{ opacity: 0, y: 24, scale: 0.98 }}
        animate={{ opacity: 1, y: 0, scale: 1 }}
        transition={{ duration: 0.7, ease: "easeOut" }}
        className="glass w-full max-w-2xl rounded-[32px] p-6 sm:p-9"
      >
        <div className="flex flex-col items-center text-center">
          <div className="animate-float">
            <SnowGlobe size={84} />
          </div>
          <p className="mt-3 text-[11px] font-bold uppercase tracking-[0.3em] text-gold-300">Season of good food</p>
          <h1 className="mt-1 font-display text-4xl font-semibold leading-[1.05] text-frost-50 sm:text-5xl">
            Meet <span className="text-gold-grad italic">Genie</span>
          </h1>
          <p className="mt-3 max-w-md text-balance text-frost-200">
            Tell me how you eat once. I'll keep every suggestion safe for you and bring something warm to your door.
          </p>
        </div>

        <div className="mt-7 space-y-6">
          <fieldset>
            <legend className="mb-2 text-xs font-bold uppercase tracking-wider text-frost-300">How do you eat?</legend>
            <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-4">
              {DIETS.map((d) => {
                const on = diet === d.id;
                return (
                  <button
                    key={d.id}
                    type="button"
                    onClick={() => setDiet(d.id)}
                    aria-pressed={on}
                    className={`focus-ring rounded-2xl border px-3 py-3 text-left transition ${
                      on
                        ? "border-gold-300/70 bg-gold-400/15 shadow-[0_0_24px_-6px_rgba(245,194,74,0.55)]"
                        : "border-white/[0.12] bg-white/5 hover:border-white/30"
                    }`}
                  >
                    <div className="flex items-center justify-between">
                      <span className="text-sm font-bold text-frost-50">{d.label}</span>
                      {on && <Check size={14} className="text-gold-300" />}
                    </div>
                    <div className="mt-0.5 text-[11px] leading-snug text-frost-300/80">{d.blurb}</div>
                  </button>
                );
              })}
            </div>
          </fieldset>

          <fieldset>
            <legend className="mb-2 text-xs font-bold uppercase tracking-wider text-frost-300">
              Any allergies? <span className="font-medium normal-case tracking-normal text-frost-300/70">(I will never suggest these)</span>
            </legend>
            <div className="flex flex-wrap gap-2">
              {ALLERGENS.map((a) => {
                const on = allergens.includes(a);
                return (
                  <button
                    key={a}
                    type="button"
                    onClick={() => toggle(a)}
                    aria-pressed={on}
                    className={`focus-ring rounded-full border px-3.5 py-1.5 text-sm font-semibold capitalize transition ${
                      on
                        ? "border-berry-400/70 bg-berry-500/20 text-berry-400"
                        : "border-white/[0.12] bg-white/5 text-frost-200 hover:border-white/30"
                    }`}
                  >
                    {a.replace("_", " ")}
                  </button>
                );
              })}
            </div>
          </fieldset>

          <fieldset>
            <legend className="mb-2 text-xs font-bold uppercase tracking-wider text-frost-300">Where are you?</legend>
            <div className="flex flex-wrap gap-2">
              {CITIES.map((c) => (
                <button
                  key={c}
                  type="button"
                  onClick={() => setCity(c)}
                  aria-pressed={city === c}
                  className={`focus-ring rounded-full border px-3.5 py-1.5 text-sm font-semibold transition ${
                    city === c
                      ? "border-holly-400/70 bg-holly-500/20 text-holly-300"
                      : "border-white/[0.12] bg-white/5 text-frost-200 hover:border-white/30"
                  }`}
                >
                  {c}
                </button>
              ))}
            </div>
          </fieldset>

          <div>
            <label htmlFor="budget" className="mb-2 flex items-baseline justify-between text-xs font-bold uppercase tracking-wider text-frost-300">
              Budget per order
              <span className="font-display text-xl normal-case tracking-normal text-gold-300">{rupees(budget)}</span>
            </label>
            <input
              id="budget"
              type="range"
              min={100}
              max={3000}
              step={50}
              value={budget}
              onChange={(e) => setBudget(Number(e.target.value))}
              className="h-2 w-full cursor-pointer appearance-none rounded-full bg-white/15 accent-[#f5c24a]"
            />
          </div>
        </div>

        {error && (
          <p role="alert" className="mt-5 rounded-xl border border-berry-500/40 bg-berry-500/10 px-3 py-2 text-sm text-berry-400">
            {error}
          </p>
        )}

        <button type="button" onClick={start} disabled={loading} className="btn-gold focus-ring mt-7 w-full !py-3.5 text-base">
          {loading ? <Loader2 size={18} className="animate-spin" /> : <Sparkles size={18} />}
          {loading ? "Lighting the lamp…" : "Start chatting with Genie"}
        </button>
        <p className="mt-3 flex items-center justify-center gap-1.5 text-center text-[11px] text-frost-300/70">
          <ShieldCheck size={12} /> Safety rules run in code, not just in a prompt. Nothing is ordered without your yes.
        </p>
      </motion.div>
    </main>
  );
}
