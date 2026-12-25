"use client";

import { useEffect, useMemo, useRef } from "react";
import { greeting, suggestions } from "@/lib/format";
import type { Order, Profile } from "@/lib/types";
import type { ChatMessage } from "@/hooks/useChat";
import { Composer } from "./Composer";
import { MessageItem } from "./Message";
import { SnowGlobe } from "./Logo";

interface Props {
  token: string;
  messages: ChatMessage[];
  busy: boolean;
  profile: Profile;
  onSend: (text: string) => void;
  onStop: () => void;
  onRetry: () => void;
  liveOrder: Order | null;
}

/** The newest successful preview that has not been placed yet: the only one with a live button. */
function findActivePreview(messages: ChatMessage[]): string | null {
  let active: string | null = null;
  for (const m of messages) {
    if (m.role !== "assistant") continue;
    for (const p of m.parts) {
      if (p.type !== "tool" || p.status !== "ok") continue;
      if (p.name === "preview_order") {
        active = (p.data as { confirmation_id?: string } | undefined)?.confirmation_id ?? null;
      } else if (p.name === "place_order" || p.name === "add_to_cart") {
        active = null;
      }
    }
  }
  return active;
}

export function ChatPanel({ token, messages, busy, profile, onSend, onStop, onRetry, liveOrder }: Props) {
  const scroller = useRef<HTMLDivElement>(null);
  const stick = useRef(true);
  const activePreviewId = useMemo(() => findActivePreview(messages), [messages]);
  const chips = useMemo(() => suggestions(), []);

  const last = messages[messages.length - 1];
  const lastText =
    last && last.role === "assistant"
      ? last.parts
          .filter((p): p is { type: "text"; text: string } => p.type === "text")
          .map((p) => p.text)
          .join(" ")
      : "";

  // follow the conversation, unless the person scrolled up to read
  useEffect(() => {
    const el = scroller.current;
    if (el && stick.current) el.scrollTo({ top: el.scrollHeight, behavior: "smooth" });
  }, [messages]);

  return (
    <section className="relative flex min-h-0 flex-1 flex-col" aria-label="Chat with Genie">
      <div
        ref={scroller}
        onScroll={(e) => {
          const el = e.currentTarget;
          stick.current = el.scrollHeight - el.scrollTop - el.clientHeight < 120;
        }}
        className="scroll-thin min-h-0 flex-1 overflow-y-auto px-3 pb-4 pt-4 sm:px-5"
      >
        {messages.length === 0 ? (
          <div className="mx-auto flex min-h-full max-w-xl flex-col items-center justify-center py-8 text-center">
            <div className="animate-float">
              <SnowGlobe size={96} />
            </div>
            <h2 className="mt-5 font-display text-4xl font-semibold leading-tight text-frost-50 sm:text-5xl">
              {greeting()}, <span className="text-gold-grad italic">hungry?</span>
            </h2>
            <p className="mt-3 max-w-md text-balance text-frost-200">
              Tell Genie what you're craving. It searches, builds your cart and brings dinner to your door, and it
              already knows you're {profile.diet === "nonveg" ? "eating anything" : profile.diet}
              {profile.allergens.length > 0 ? ` and avoiding ${profile.allergens.join(", ").replace("_", " ")}` : ""}.
            </p>
            <div className="mt-7 flex flex-wrap justify-center gap-2.5">
              {chips.map((c, i) => (
                <button
                  key={c.label}
                  type="button"
                  onClick={() => onSend(c.prompt)}
                  style={{ animationDelay: `${i * 90}ms` }}
                  className="glass-soft focus-ring animate-rise rounded-full px-4 py-2 text-sm font-semibold text-frost-100 transition hover:-translate-y-0.5 hover:border-gold-300/50 hover:text-gold-200"
                >
                  {c.label}
                </button>
              ))}
            </div>
          </div>
        ) : (
          <div className="mx-auto max-w-3xl space-y-5">
            {messages.map((m) => (
              <MessageItem
                key={m.id}
                message={m}
                busy={busy}
                activePreviewId={activePreviewId}
                onAsk={onSend}
                onRetry={onRetry}
                liveOrder={liveOrder}
              />
            ))}
          </div>
        )}
      </div>
      <div className="mx-auto w-full max-w-3xl">
        <Composer token={token} busy={busy} onSend={onSend} onStop={onStop} lastReply={lastText} replyKey={last?.id ?? ""} />
      </div>
    </section>
  );
}
