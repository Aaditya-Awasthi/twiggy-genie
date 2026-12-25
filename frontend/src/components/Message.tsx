import { memo } from "react";
import { RefreshCw, WifiOff } from "lucide-react";
import type { AssistantMessage, ChatMessage } from "@/hooks/useChat";
import type { MenuResult, Order, Preview, SearchResult } from "@/lib/types";
import { Markdown } from "./Markdown";
import { MenuCard, RestaurantCards } from "./RestaurantCards";
import { OrderCard } from "./OrderCard";
import { PreviewCard } from "./PreviewCard";
import { SnowGlobe } from "./Logo";
import { ToolStep } from "./ToolStep";

interface Props {
  message: ChatMessage;
  busy: boolean;
  activePreviewId: string | null;
  onAsk: (text: string) => void;
  onRetry: () => void;
  liveOrder: Order | null;
}

function Rich({ part, busy, activePreviewId, onAsk, liveOrder }: { part: Extract<AssistantMessage["parts"][number], { type: "tool" }> } & Omit<Props, "message" | "onRetry">) {
  if (part.status !== "ok" || part.data == null) return null;
  switch (part.name) {
    case "search_restaurants":
      return <RestaurantCards data={part.data as SearchResult} busy={busy} onAsk={onAsk} />;
    case "get_menu":
      return <MenuCard data={part.data as MenuResult} busy={busy} onAsk={onAsk} />;
    case "preview_order": {
      const p = part.data as Preview;
      return <PreviewCard preview={p} active={p.confirmation_id === activePreviewId} busy={busy} onAsk={onAsk} />;
    }
    case "place_order":
    case "cancel_order": {
      // show the live copy so the card in the chat moves along with the delivery
      const o = part.data as Order;
      return <OrderCard order={liveOrder && liveOrder.id === o.id ? liveOrder : o} busy={busy} onAsk={onAsk} />;
    }
    default:
      return null;
  }
}

function MessageView({ message, busy, activePreviewId, onAsk, onRetry, liveOrder }: Props) {
  if (message.role === "user") {
    return (
      <div className="flex justify-end animate-rise">
        <div className="max-w-[85%] rounded-3xl rounded-br-lg bg-gradient-to-br from-berry-500 to-berry-700 px-4 py-2.5 text-[15px] leading-relaxed text-white shadow-[0_10px_30px_-12px_rgba(238,68,85,0.8)]">
          {message.text}
        </div>
      </div>
    );
  }

  const waiting = message.streaming && message.parts.length === 0;
  return (
    <div className="flex gap-3 animate-rise">
      <div className="mt-1 hidden shrink-0 sm:block">
        <SnowGlobe size={32} />
      </div>
      <div className="min-w-0 flex-1 space-y-2.5">
        {message.parts.map((part, i) => {
          // Several searches in a row: show one step (with a count) and one set of cards.
          let repeat = 1;
          if (part.type === "tool" && part.name === "search_restaurants") {
            const next = message.parts[i + 1];
            if (next && next.type === "tool" && next.name === "search_restaurants") return null;
            for (let k = i - 1; k >= 0; k--) {
              const earlier = message.parts[k];
              if (earlier.type === "tool" && earlier.name === "search_restaurants") repeat++;
              else break;
            }
          }
          if (part.type === "text") {
            const last = i === message.parts.length - 1;
            return (
              <div
                key={i}
                className="glass-soft max-w-[95%] rounded-3xl rounded-tl-lg px-4 py-2.5 text-[15px] text-frost-100"
              >
                <Markdown text={part.text} />
                {message.streaming && last && (
                  <span className="ml-0.5 inline-block h-4 w-[2px] translate-y-0.5 animate-caret bg-gold-300" />
                )}
              </div>
            );
          }
          if (part.type === "tool") {
            return (
              <div key={part.id} className="space-y-2.5">
                <ToolStep part={part} count={repeat} />
                <Rich part={part} busy={busy} activePreviewId={activePreviewId} onAsk={onAsk} liveOrder={liveOrder} />
              </div>
            );
          }
          return (
            <div
              key={i}
              role="alert"
              className="flex flex-wrap items-center gap-3 rounded-2xl border border-berry-500/40 bg-berry-500/10 px-4 py-3 text-sm text-berry-400"
            >
              {part.network && <WifiOff size={16} />}
              <span className="min-w-0 flex-1">{part.message}</span>
              <button type="button" onClick={onRetry} disabled={busy} className="btn-ghost focus-ring !py-1.5 text-xs">
                <RefreshCw size={12} /> Try again
              </button>
            </div>
          );
        })}

        {waiting && (
          <div className="glass-soft inline-flex items-center gap-1.5 rounded-full px-4 py-3" aria-label="Genie is thinking">
            {[0, 1, 2].map((d) => (
              <span
                key={d}
                className="h-2 w-2 animate-twinkle rounded-full bg-gold-300"
                style={{ animationDelay: `${d * 0.25}s`, animationDuration: "1.1s" }}
              />
            ))}
          </div>
        )}

        {!message.streaming && message.stats && message.stats.tool_calls > 0 && (
          <div className="text-[11px] text-frost-300/60">
            {message.stats.tool_calls} tool call{message.stats.tool_calls === 1 ? "" : "s"} ·{" "}
            {(message.stats.latency_ms / 1000).toFixed(1)}s
          </div>
        )}
      </div>
    </div>
  );
}

export const MessageItem = memo(MessageView);
