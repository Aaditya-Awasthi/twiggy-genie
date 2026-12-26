import type { Cart, ChatEvent, GroupDish, GroupView, Memories, Order, Profile, Suggestions } from "./types";

export const API_URL = (process.env.NEXT_PUBLIC_API_URL ?? "http://127.0.0.1:8000").replace(/\/$/, "");

export class ApiError extends Error {
  status: number;
  code?: string;

  constructor(message: string, status: number, code?: string) {
    super(message);
    this.status = status;
    this.code = code;
  }
}

async function fail(res: Response): Promise<never> {
  let message = `Request failed (${res.status})`;
  let code: string | undefined;
  try {
    const body = await res.json();
    if (body?.error?.message) {
      message = body.error.message;
      code = body.error.code;
    } else if (typeof body?.detail === "string") {
      message = body.detail;
    } else if (Array.isArray(body?.detail) && body.detail[0]?.msg) {
      message = body.detail[0].msg;
    }
  } catch {
    /* not JSON */
  }
  throw new ApiError(message, res.status, code);
}

async function request<T>(path: string, token: string | null, init: RequestInit = {}): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`${API_URL}${path}`, {
      ...init,
      headers: {
        "Content-Type": "application/json",
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
        ...(init.headers ?? {}),
      },
    });
  } catch {
    throw new ApiError(`Cannot reach the Twiggy server at ${API_URL}. Is it running?`, 0, "network");
  }
  if (!res.ok) await fail(res);
  if (res.status === 204) return undefined as T;
  return (await res.json()) as T;
}

export const api = {
  /** A fresh test user with the chosen profile. Used for the guest sign-in. */
  async guest(profile: Profile): Promise<string> {
    const out = await request<{ token: string }>("/api/eval/token", null, {
      method: "POST",
      body: JSON.stringify(profile),
    });
    return out.token;
  },
  me: (token: string) => request<{ name: string; diet: string; city: string }>("/api/me", token),
  cart: (token: string) => request<Cart>("/api/cart", token),
  setQuantity: (token: string, dishId: string, quantity: number) =>
    request<Cart>(`/api/cart/items/${encodeURIComponent(dishId)}`, token, {
      method: "PATCH",
      body: JSON.stringify({ quantity }),
    }),
  clearCart: (token: string) => request<Cart>("/api/cart", token, { method: "DELETE" }),
  orders: (token: string) => request<Order[]>("/api/orders", token),
  order: (token: string, id: string) => request<Order>(`/api/orders/${encodeURIComponent(id)}`, token),
  suggestions: (token: string) => request<Suggestions>("/api/suggestions", token),
  memories: (token: string) => request<Memories>("/api/me/memories", token),
  addMemory: (token: string, text: string) =>
    request<{ id: string; text: string }>("/api/me/memories", token, {
      method: "POST",
      body: JSON.stringify({ text }),
    }),
  forgetMemory: (token: string, id: string) =>
    request<void>(`/api/me/memories/${encodeURIComponent(id)}`, token, { method: "DELETE" }),
  createGroup: (token: string) => request<{ code: string; path: string }>("/api/groups", token, { method: "POST" }),
  group: (code: string) => request<GroupView>(`/api/groups/${encodeURIComponent(code)}`, null),
  groupDishes: (code: string, q: string) =>
    request<{ dishes: GroupDish[] }>(`/api/groups/${encodeURIComponent(code)}/dishes?q=${encodeURIComponent(q)}`, null),
  addGroupItem: (code: string, guest_name: string, dish_id: string, quantity = 1) =>
    request<GroupView>(`/api/groups/${encodeURIComponent(code)}/items`, null, {
      method: "POST",
      body: JSON.stringify({ guest_name, dish_id, quantity }),
    }),
  checkoutGroup: (token: string, code: string) =>
    request<Cart>(`/api/groups/${encodeURIComponent(code)}/checkout`, token, { method: "POST" }),
  /** Speech to text on the server, for browsers whose own speech service is unavailable. */
  async transcribe(token: string, audio: Blob, lang: "en" | "hi"): Promise<string> {
    let res: Response;
    try {
      res = await fetch(`${API_URL}/api/voice/transcribe?lang=${lang}`, {
        method: "POST",
        headers: { Authorization: `Bearer ${token}`, "Content-Type": audio.type || "audio/webm" },
        body: audio,
      });
    } catch {
      throw new ApiError(`Cannot reach the Twiggy server at ${API_URL}. Is it running?`, 0, "network");
    }
    if (!res.ok) await fail(res);
    return ((await res.json()) as { text: string }).text;
  },
  resetChat: (token: string, conversationId: string) =>
    request<void>(`/api/chat/${encodeURIComponent(conversationId)}`, token, { method: "DELETE" }),
};

/** Send one message to Genie and yield the events the server streams back. */
export async function* streamChat(
  token: string,
  message: string,
  conversationId: string | null,
  signal: AbortSignal,
): AsyncGenerator<ChatEvent> {
  let res: Response;
  try {
    res = await fetch(`${API_URL}/api/chat`, {
      method: "POST",
      headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
      body: JSON.stringify({ message, conversation_id: conversationId }),
      signal,
    });
  } catch {
    if (signal.aborted) return;
    throw new ApiError(`Cannot reach the Twiggy server at ${API_URL}. Is it running?`, 0, "network");
  }
  if (!res.ok || !res.body) await fail(res);

  const reader = res.body!.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true }).replace(/\r\n/g, "\n");
      let cut: number;
      while ((cut = buffer.indexOf("\n\n")) !== -1) {
        const block = buffer.slice(0, cut);
        buffer = buffer.slice(cut + 2);
        const line = block.split("\n").find((l) => l.startsWith("data:"));
        if (!line) continue;
        try {
          yield JSON.parse(line.slice(5).trim()) as ChatEvent;
        } catch {
          /* ignore a malformed event */
        }
      }
    }
  } catch (err) {
    if (signal.aborted) return;
    throw err;
  } finally {
    reader.releaseLock();
  }
}

/** Server-sent events from a GET endpoint (order tracking). Ends when the server ends it. */
export async function* streamOrders(token: string, signal: AbortSignal): AsyncGenerator<Order> {
  let res: Response;
  try {
    res = await fetch(`${API_URL}/api/orders/stream`, {
      headers: { Authorization: `Bearer ${token}` },
      signal,
    });
  } catch {
    return;
  }
  if (!res.ok || !res.body) return;
  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true }).replace(/\r\n/g, "\n");
      let cut: number;
      while ((cut = buffer.indexOf("\n\n")) !== -1) {
        const block = buffer.slice(0, cut);
        buffer = buffer.slice(cut + 2);
        const line = block.split("\n").find((l) => l.startsWith("data:"));
        if (!line) continue;
        try {
          const event = JSON.parse(line.slice(5).trim()) as { type: string; order?: Order };
          if (event.type === "order" && event.order) yield event.order;
        } catch {
          /* ignore a malformed event */
        }
      }
    }
  } catch {
    /* a dropped connection: polling keeps the order fresh */
  } finally {
    reader.releaseLock();
  }
}
