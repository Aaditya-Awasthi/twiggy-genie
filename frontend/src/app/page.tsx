"use client";

import { useCallback, useEffect, useState } from "react";
import { MessageCircle, ShoppingBag } from "lucide-react";
import { ApiError, api } from "@/lib/api";
import { clearSession, loadSession, saveSession, type Session } from "@/lib/session";
import type { Profile } from "@/lib/types";
import { useCart } from "@/hooks/useCart";
import { useChat } from "@/hooks/useChat";
import { useOrders } from "@/hooks/useOrders";
import { Backdrop } from "@/components/Backdrop";
import { CartPanel } from "@/components/CartPanel";
import { ChatPanel } from "@/components/ChatPanel";
import { GroupDialog } from "@/components/GroupDialog";
import { Header } from "@/components/Header";
import { Lights } from "@/components/Lights";
import { MemoryDialog } from "@/components/MemoryDialog";
import { Onboarding } from "@/components/Onboarding";
import { SnowCanvas } from "@/components/SnowCanvas";
import { TrackerPanel } from "@/components/TrackerPanel";

function Genie({ session, onSignOut }: { session: Session; onSignOut: () => void }) {
  const { token, profile } = session;
  const [tab, setTab] = useState<"chat" | "cart">("chat");
  const [dialog, setDialog] = useState<"memory" | "group" | null>(null);
  const cart = useCart(token, onSignOut);
  const orders = useOrders(token);

  const chat = useChat({
    token,
    onCart: cart.apply,
    onOrder: orders.setOrder,
    onSettled: cart.refresh,
    onUnauthorized: onSignOut,
  });

  const count = cart.cart?.item_count ?? 0;

  return (
    <div className="relative z-20 flex h-full flex-col">
      <Header profile={profile} busy={chat.busy} onNewChat={chat.reset}
        onSignOut={onSignOut}
        onMemory={() => setDialog("memory")}
        onGroup={() => setDialog("group")}
      />
      {dialog === "memory" && <MemoryDialog token={token} onClose={() => setDialog(null)} />}
      {dialog === "group" && (
        <GroupDialog
          token={token}
          onClose={() => setDialog(null)}
          onCheckedOut={() => {
            cart.refresh();
            chat.send("My friends picked their dishes for our group order and the cart is ready. Please show me the order preview.");
          }}
        />
      )}

      <div className="flex min-h-0 flex-1 gap-4 px-0 pb-0 sm:px-4 sm:pb-4 lg:px-6 lg:pb-5">
        <div className={`${tab === "chat" ? "flex" : "hidden"} min-w-0 flex-1 flex-col md:flex`}>
          <div className="glass flex min-h-0 flex-1 flex-col overflow-hidden sm:rounded-[32px]">
            <ChatPanel
              token={token}
              messages={chat.messages}
              busy={chat.busy}
              profile={profile}
              onSend={chat.send}
              onStop={chat.stop}
              onRetry={chat.retry}
              liveOrder={orders.order}
            />
          </div>
        </div>

        <aside
          className={`${tab === "cart" ? "flex" : "hidden"} scroll-thin w-full min-w-0 flex-col gap-4 overflow-y-auto px-3 pb-3 sm:px-0 sm:pb-0 md:flex md:w-[360px] md:shrink-0 lg:w-[390px]`}
        >
          <TrackerPanel order={orders.order} busy={chat.busy} onAsk={chat.send} />
          <CartPanel
            cart={cart.cart}
            profile={profile}
            disabled={chat.busy}
            onQuantity={cart.setQuantity}
            onClear={cart.clear}
          />
        </aside>
      </div>

      <nav className="glass relative z-20 grid grid-cols-2 gap-1 p-1.5 md:hidden" aria-label="Switch view">
        {(
          [
            ["chat", "Chat", MessageCircle],
            ["cart", "Cart", ShoppingBag],
          ] as const
        ).map(([id, label, Icon]) => (
          <button
            key={id}
            type="button"
            onClick={() => setTab(id)}
            aria-pressed={tab === id}
            className={`focus-ring relative flex items-center justify-center gap-2 rounded-full py-2.5 text-sm font-bold transition ${
              tab === id ? "bg-gold-400 text-night-950" : "text-frost-200"
            }`}
          >
            <Icon size={16} /> {label}
            {id === "cart" && count > 0 && (
              <span className="rounded-full bg-berry-500 px-1.5 text-[11px] text-white">{count}</span>
            )}
          </button>
        ))}
      </nav>
    </div>
  );
}

export default function Page() {
  const [ready, setReady] = useState(false);
  const [session, setSession] = useState<Session | null>(null);

  // read the saved session after mount (localStorage does not exist on the server)
  useEffect(() => {
    const saved = loadSession();
    if (!saved) {
      setReady(true);
      return;
    }
    api
      .me(saved.token)
      .then(() => setSession(saved))
      .catch((err) => {
        // an unreachable server keeps the session; only a rejected token clears it
        if (err instanceof ApiError && err.status === 401) clearSession();
        else setSession(saved);
      })
      .finally(() => setReady(true));
  }, []);

  const signOut = useCallback(() => {
    clearSession();
    setSession(null);
  }, []);

  const onReady = useCallback((token: string, profile: Profile) => {
    const next = { token, profile };
    saveSession(next);
    setSession(next);
  }, []);

  return (
    <div className="relative h-full overflow-hidden">
      <Backdrop dim={Boolean(session)} />
      <SnowCanvas count={150} />
      <Lights />
      {ready && (session ? <Genie key={session.token} session={session} onSignOut={signOut} /> : <Onboarding onReady={onReady} />)}
      <SnowCanvas front count={14} />
    </div>
  );
}
