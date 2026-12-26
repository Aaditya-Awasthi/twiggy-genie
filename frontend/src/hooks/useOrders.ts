"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { api, streamOrders } from "@/lib/api";
import { FINAL_STATUSES, type Order } from "@/lib/types";

const POLL_MS = 10000; // safety net only: stages arrive instantly over the SSE stream

/** The order Genie is delivering right now. Stages are pushed over SSE; a slow poll backs it up. */
export function useOrders(token: string) {
  const [order, setOrderState] = useState<Order | null>(null);
  const [recent, setRecent] = useState<Order[]>([]);
  const orderRef = useRef<Order | null>(null);

  const setOrder = useCallback((next: Order) => {
    orderRef.current = next;
    setOrderState(next);
    setRecent((all) => [next, ...all.filter((o) => o.id !== next.id)].slice(0, 5));
  }, []);

  // first load: show the newest order, if any
  useEffect(() => {
    let cancelled = false;
    api
      .orders(token)
      .then((list) => {
        if (cancelled || list.length === 0) return;
        const sorted = [...list].sort((a, b) => b.placed_at.localeCompare(a.placed_at));
        setRecent(sorted.slice(0, 5));
        const first = sorted[0];
        if (!orderRef.current) {
          orderRef.current = first;
          setOrderState(first);
        }
      })
      .catch(() => undefined);
    return () => {
      cancelled = true;
    };
  }, [token]);

  // live updates: the server pushes every new stage as it happens
  const [streamKey, setStreamKey] = useState(0);
  const activeStreamId = order && !FINAL_STATUSES.includes(order.status) ? order.id : null;
  useEffect(() => {
    if (!activeStreamId) return;
    const controller = new AbortController();
    (async () => {
      for await (const fresh of streamOrders(token, controller.signal)) {
        setRecent((all) => all.map((o) => (o.id === fresh.id ? fresh : o)));
        if (orderRef.current?.id === fresh.id) {
          orderRef.current = fresh;
          setOrderState(fresh);
        }
      }
      // the stream closed while the order is still live (network blip): reconnect shortly
      if (!controller.signal.aborted && orderRef.current && !FINAL_STATUSES.includes(orderRef.current.status)) {
        window.setTimeout(() => !controller.signal.aborted && setStreamKey((k) => k + 1), 4000);
      }
    })();
    return () => controller.abort();
  }, [activeStreamId, token, streamKey]);

  // keep the active order moving
  const activeId = order && !FINAL_STATUSES.includes(order.status) ? order.id : null;
  useEffect(() => {
    if (!activeId) return;
    const timer = window.setInterval(() => {
      if (document.hidden) return;
      api
        .order(token, activeId)
        .then((fresh) => {
          orderRef.current = fresh;
          setOrderState(fresh);
          setRecent((all) => all.map((o) => (o.id === fresh.id ? fresh : o)));
        })
        .catch(() => undefined);
    }, POLL_MS);
    return () => window.clearInterval(timer);
  }, [activeId, token]);

  return { order, recent, setOrder };
}
