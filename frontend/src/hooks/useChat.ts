"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { ApiError, api, streamChat } from "@/lib/api";
import type { Cart, Order, ToolError } from "@/lib/types";

export type ToolStatus = "running" | "ok" | "error" | "blocked";

export type Part =
  | { type: "text"; text: string }
  | {
      type: "tool";
      id: string;
      name: string;
      args: Record<string, unknown>;
      status: ToolStatus;
      data?: unknown;
      error?: ToolError;
      startedAt: number;
      ms?: number;
    }
  | { type: "error"; message: string; network: boolean };

export interface Stats {
  latency_ms: number;
  tool_calls: number;
  input_tokens: number;
  output_tokens: number;
}

export interface UserMessage {
  id: string;
  role: "user";
  text: string;
}

export interface AssistantMessage {
  id: string;
  role: "assistant";
  parts: Part[];
  streaming: boolean;
  stats?: Stats;
}

export type ChatMessage = UserMessage | AssistantMessage;

interface Options {
  token: string;
  onCart: (cart: Cart) => void;
  onOrder: (order: Order) => void;
  onSettled: () => void;
  onUnauthorized: () => void;
}

const ORDER_TOOLS = new Set(["place_order", "track_order", "cancel_order"]);

let counter = 0;
const nextId = (prefix: string) => `${prefix}-${Date.now().toString(36)}-${counter++}`;

function appendText(parts: Part[], text: string): Part[] {
  const last = parts[parts.length - 1];
  if (last && last.type === "text") {
    return [...parts.slice(0, -1), { type: "text", text: last.text + text }];
  }
  return [...parts, { type: "text", text }];
}

export function useChat(options: Options) {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [busy, setBusy] = useState(false);
  const optionsRef = useRef(options);
  const busyRef = useRef(false);
  const conversationId = useRef<string | null>(null);
  const controller = useRef<AbortController | null>(null);

  useEffect(() => {
    optionsRef.current = options;
  });

  const patch = useCallback((id: string, fn: (m: AssistantMessage) => AssistantMessage) => {
    setMessages((all) => all.map((m) => (m.id === id && m.role === "assistant" ? fn(m) : m)));
  }, []);

  const send = useCallback(
    async (text: string) => {
      const trimmed = text.trim();
      if (!trimmed || busyRef.current) return;
      busyRef.current = true;
      setBusy(true);

      const assistantId = nextId("a");
      setMessages((all) => [
        ...all,
        { id: nextId("u"), role: "user", text: trimmed },
        { id: assistantId, role: "assistant", parts: [], streaming: true },
      ]);

      const ctrl = new AbortController();
      controller.current = ctrl;
      const { token } = optionsRef.current;

      try {
        for await (const ev of streamChat(token, trimmed, conversationId.current, ctrl.signal)) {
          switch (ev.type) {
            case "start":
              conversationId.current = ev.conversation_id;
              break;
            case "token":
              patch(assistantId, (m) => ({ ...m, parts: appendText(m.parts, ev.text) }));
              break;
            case "tool_call":
              patch(assistantId, (m) => ({
                ...m,
                parts: [
                  ...m.parts,
                  {
                    type: "tool",
                    id: ev.id,
                    name: ev.name,
                    args: ev.args,
                    status: "running",
                    startedAt: Date.now(),
                  },
                ],
              }));
              break;
            case "tool_result":
              patch(assistantId, (m) => ({
                ...m,
                parts: m.parts.map((p) =>
                  p.type === "tool" && p.id === ev.id
                    ? {
                        ...p,
                        status: ev.blocked ? "blocked" : ev.ok ? "ok" : "error",
                        data: ev.data,
                        error: ev.error,
                        ms: Date.now() - p.startedAt,
                      }
                    : p,
                ),
              }));
              if (ev.ok && ORDER_TOOLS.has(ev.name) && ev.data) {
                optionsRef.current.onOrder(ev.data as Order);
              }
              break;
            case "cart":
              optionsRef.current.onCart(ev.cart);
              break;
            case "done":
              patch(assistantId, (m) => ({
                ...m,
                stats: {
                  latency_ms: ev.latency_ms,
                  tool_calls: ev.tool_calls,
                  input_tokens: ev.input_tokens,
                  output_tokens: ev.output_tokens,
                },
              }));
              break;
            case "error":
              patch(assistantId, (m) => ({
                ...m,
                parts: [...m.parts, { type: "error", message: ev.message, network: false }],
              }));
              break;
          }
        }
      } catch (err) {
        if (err instanceof ApiError && err.status === 401) {
          optionsRef.current.onUnauthorized();
        } else {
          const message = err instanceof Error ? err.message : "Something went wrong.";
          const network = err instanceof ApiError && err.code === "network";
          patch(assistantId, (m) => ({
            ...m,
            parts: [...m.parts, { type: "error", message, network }],
          }));
        }
      } finally {
        patch(assistantId, (m) => ({
          ...m,
          streaming: false,
          // a tool that never answered must not spin forever
          parts: m.parts.map((p) =>
            p.type === "tool" && p.status === "running" ? { ...p, status: "error" as const } : p,
          ),
        }));
        busyRef.current = false;
        setBusy(false);
        controller.current = null;
        optionsRef.current.onSettled();
      }
    },
    [patch],
  );

  const stop = useCallback(() => {
    controller.current?.abort();
  }, []);

  const reset = useCallback(async () => {
    controller.current?.abort();
    const id = conversationId.current;
    conversationId.current = null;
    setMessages([]);
    if (id) {
      try {
        await api.resetChat(optionsRef.current.token, id);
      } catch {
        /* the server forgets old chats by itself */
      }
    }
  }, []);

  /** Drop the failed exchange and ask again. */
  const retry = useCallback(() => {
    if (busyRef.current) return;
    const all = messagesRef.current;
    const lastUser = [...all].reverse().find((m): m is UserMessage => m.role === "user");
    if (!lastUser) return;
    setMessages((m) => m.slice(0, Math.max(0, m.length - 2)));
    void send(lastUser.text);
  }, [send]);

  const messagesRef = useRef<ChatMessage[]>([]);
  useEffect(() => {
    messagesRef.current = messages;
  }, [messages]);

  return { messages, busy, send, stop, reset, retry };
}
