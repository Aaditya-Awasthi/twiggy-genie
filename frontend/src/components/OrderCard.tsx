import { Ban, Clock, MapPin, PartyPopper } from "lucide-react";
import { rupees } from "@/lib/format";
import type { Order } from "@/lib/types";
import { FINAL_STATUSES } from "@/lib/types";
import { Tracker } from "./Tracker";

export function OrderCard({
  order,
  onAsk,
  busy,
  compact = false,
}: {
  order: Order;
  onAsk?: (text: string) => void;
  busy?: boolean;
  compact?: boolean;
}) {
  const active = !FINAL_STATUSES.includes(order.status);
  return (
    <div className="glass animate-rise overflow-hidden rounded-3xl">
      <div className="flex items-start justify-between gap-3 px-4 pt-4">
        <div className="min-w-0">
          <div className="text-[10px] font-bold uppercase tracking-[0.18em] text-gold-300">
            {order.status === "DELIVERED" ? "Delivered" : order.status === "CANCELLED" ? "Cancelled" : "Your order"}
          </div>
          <h4 className="truncate font-display text-lg font-semibold text-frost-50">{order.restaurant_name}</h4>
          <div className="font-mono text-[11px] text-frost-300/70">{order.id}</div>
        </div>
        <div className="text-right">
          <div className="font-display text-xl font-semibold text-gold-300">{rupees(order.total)}</div>
          {active && (
            <div className="mt-0.5 flex items-center justify-end gap-1 text-xs text-frost-200">
              <Clock size={12} />
              {order.eta_remaining_minutes > 0 ? `~${order.eta_remaining_minutes} min` : "arriving"}
            </div>
          )}
        </div>
      </div>

      <Tracker status={order.status} />

      {!compact && (
        <ul className="mx-4 mt-1 space-y-0.5 border-t border-white/10 pt-2 text-sm text-frost-200">
          {order.items.map((it) => (
            <li key={it.dish_id} className="flex justify-between gap-3">
              <span className="truncate">
                {it.quantity} × {it.name}
              </span>
              <span className="shrink-0 text-frost-300">{rupees(it.line_total)}</span>
            </li>
          ))}
        </ul>
      )}

      <div className="flex items-center justify-between gap-3 px-4 pb-4 pt-3">
        <span className="flex min-w-0 items-center gap-1.5 text-xs text-frost-300/80">
          <MapPin size={12} className="shrink-0" />
          <span className="truncate">
            {order.address.line1}, {order.address.city}
          </span>
        </span>
        {order.status === "DELIVERED" && (
          <span className="flex items-center gap-1 text-xs font-bold text-holly-300">
            <PartyPopper size={14} /> Enjoy your meal!
          </span>
        )}
        {order.cancellable && onAsk && (
          <button
            type="button"
            disabled={busy}
            onClick={() => onAsk("Please cancel my order")}
            className="btn-ghost focus-ring !px-3 !py-1.5 text-xs disabled:opacity-50"
          >
            <Ban size={12} /> Cancel
          </button>
        )}
      </div>
    </div>
  );
}
