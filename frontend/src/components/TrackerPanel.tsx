import { Radio } from "lucide-react";
import { FINAL_STATUSES, type Order } from "@/lib/types";
import { OrderCard } from "./OrderCard";

export function TrackerPanel({
  order,
  busy,
  onAsk,
}: {
  order: Order | null;
  busy: boolean;
  onAsk: (text: string) => void;
}) {
  if (!order) return null;
  const live = !FINAL_STATUSES.includes(order.status);
  return (
    <div className="space-y-2">
      <div className="flex items-center gap-2 px-1 text-[11px] font-bold uppercase tracking-[0.18em] text-frost-300">
        {live ? (
          <>
            <Radio size={12} className="animate-pulse text-berry-400" /> Live tracking
          </>
        ) : (
          "Latest order"
        )}
      </div>
      <OrderCard order={order} busy={busy} onAsk={onAsk} compact />
    </div>
  );
}
