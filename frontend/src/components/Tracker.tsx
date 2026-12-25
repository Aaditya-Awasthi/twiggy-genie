import { Check, ChefHat, ClipboardList, PackageCheck, ThumbsUp } from "lucide-react";
import type { OrderStatus } from "@/lib/types";

const STAGES: { status: OrderStatus; label: string; icon: typeof Check }[] = [
  { status: "PLACED", label: "Placed", icon: ClipboardList },
  { status: "ACCEPTED", label: "Accepted", icon: ThumbsUp },
  { status: "PREPARING", label: "Cooking", icon: ChefHat },
  { status: "OUT_FOR_DELIVERY", label: "On the way", icon: PackageCheck },
  { status: "DELIVERED", label: "Delivered", icon: Check },
];

function Sleigh() {
  return (
    <svg width="34" height="22" viewBox="0 0 34 22" aria-hidden="true" className="drop-shadow-[0_2px_6px_rgba(245,194,74,0.8)]">
      <path d="M3 15 Q3 19 8 19 H27 Q31 19 31 15" fill="none" stroke="#f5c24a" strokeWidth="1.8" strokeLinecap="round" />
      <path d="M6 11 H26 L24 17 H8 Z" fill="#ee4455" />
      <path d="M6 11 Q4 7 8 6 H14 L14 11 Z" fill="#c92a3c" />
      <rect x="15" y="4" width="8" height="7" rx="1.2" fill="#25a56b" />
      <rect x="18" y="4" width="2" height="7" fill="#f9d778" />
      <circle cx="29" cy="9" r="2.4" fill="#fde9b0" />
      <circle cx="24.5" cy="2.5" r="1" fill="#fff" />
    </svg>
  );
}

/** Five stages; a little sleigh rides along a glowing line to the current one. */
export function Tracker({ status }: { status: OrderStatus }) {
  if (status === "CANCELLED") {
    return (
      <div className="rounded-xl border border-berry-500/30 bg-berry-500/10 px-3 py-2 text-sm font-semibold text-berry-400">
        This order was cancelled.
      </div>
    );
  }
  const current = Math.max(0, STAGES.findIndex((s) => s.status === status));
  const pct = (current / (STAGES.length - 1)) * 100;

  return (
    <div className="px-9 pb-1 pt-7" role="img" aria-label={`Order status: ${STAGES[current].label}`}>
      <div className="relative">
        <div className="absolute left-0 right-0 top-[15px] h-1 rounded-full bg-white/10" />
        <div
          className="absolute left-0 top-[15px] h-1 rounded-full bg-gradient-to-r from-holly-500 via-gold-400 to-gold-200 shadow-[0_0_14px_rgba(245,194,74,0.7)] transition-all duration-1000 ease-out"
          style={{ width: `${pct}%` }}
        />
        <div
          className="absolute top-[-14px] -translate-x-1/2 transition-all duration-1000 ease-out"
          style={{ left: `${pct}%` }}
        >
          <div className={status === "DELIVERED" ? "" : "animate-float"}>
            <Sleigh />
          </div>
        </div>
        <ol className="relative flex justify-between">
          {STAGES.map((s, i) => {
            const done = i < current || status === "DELIVERED";
            const active = i === current && status !== "DELIVERED";
            const Icon = s.icon;
            return (
              <li key={s.status} className="flex w-0 flex-col items-center">
                <span
                  className={`flex h-[30px] w-[30px] items-center justify-center rounded-full border-2 transition-colors duration-700 ${
                    done
                      ? "border-holly-400 bg-holly-600 text-white"
                      : active
                        ? "animate-pulsering border-gold-400 bg-night-800 text-gold-300"
                        : "border-white/20 bg-night-800 text-frost-300/50"
                  }`}
                >
                  <Icon size={14} />
                </span>
                <span
                  className={`mt-1.5 whitespace-nowrap text-[10px] font-bold uppercase tracking-wide ${
                    done || active ? "text-frost-100" : "text-frost-300/50"
                  }`}
                >
                  {s.label}
                </span>
              </li>
            );
          })}
        </ol>
      </div>
    </div>
  );
}
