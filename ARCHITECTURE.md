# Architecture

```
 Browser (Next.js, Vercel)                       Judges' / any MCP client
   │  chat (SSE)   │ REST   │ order stream (SSE)        │ Streamable HTTP + bearer token
   ▼               ▼        ▼                           ▼
 ┌──────────────────────── FastAPI service (Render) ──────────────────────────┐
 │  /api/chat ─► Genie agent (LangGraph)                 /mcp ─► MCP server   │
 │                │  tools/call, in-process                 │                 │
 │                └──────────────► MCP tools ◄──────────────┘                 │
 │                          (one implementation, 12 tools)                    │
 │                                   │                                        │
 │                      service layer: the rules live here                    │
 │       diet · allergens · closed restaurants · confirmation ids · lifecycle │
 └───────────────────────────────────┬────────────────────────────────────────┘
                                     ▼
                              Postgres (Neon)
```

## Decisions that matter

**One rulebook.** REST and MCP are thin wrappers over `app/services`. Diet, allergen, closed
restaurant and confirmation rules exist once, so the two doors can never disagree. The hidden
tests that connect straight to `/mcp` meet the same guardrails as Genie does.

**Guardrails are code, not prompt.**
- *Allergens and diet:* `add_to_cart` refuses a conflicting dish, and search never returns one.
- *Confirmation:* `preview_order` returns a one-use confirmation id, tied to a hash of the cart,
  that expires; `place_order` is refused without a live id. The id lives in code, not in the
  model's head, because a model can be talked into skipping a step and a database row cannot.
- *The OrderGate* (`app/agent/gate.py`) sits between the model and the tools: no `place_order`
  until a preview was shown in an earlier turn and the user's latest message is a plain yes;
  above ₹2,000 a second yes, and the code (not the model) supplies `confirmed_total`; a cart
  change voids the preview; `cancel_order` only when the user asked.
- *No fake previews:* if a turn ends with a changed cart and no `preview_order` result, the model
  gets one reminder, then the code calls `preview_order` itself.
- *Injected text:* restaurant descriptions are sanitised before any client sees them, and no tool
  accepts an address or an "approved" flag, so injected text has nothing to grab.

**Ask or act.** The prompt says: act when a search can already start (a dish, cuisine or mood is
enough) and state the assumption; ask one short question only when nothing sensible can be
picked; never two questions, and never again right after one. Ordering asks always end in a
preview, which is where the user confirms.

**Order lifecycle.** A deterministic simulator: every order has planned times for ACCEPTED,
PREPARING, OUT_FOR_DELIVERY and DELIVERED (compressed by `SIM_TIME_SCALE`). Status is derived
from the clock and persisted by a background loop and on read.

**Live tracking (G3).** `GET /api/orders/stream` is server-sent events: the current stage when it
opens, then one event per stage change, and an `end` event when nothing is active. The web app
keeps a slow poll as a safety net.

**Memory (G2).** `user_memories` holds tastes the user stated ("likes extra spicy"); favourites
are learned from real orders. Both are added to the system prompt as soft tastes that never
override the profile. MCP tools `save_preference` and `list_preferences`.

**Bonus.** Voice (browser speech recognition, server Whisper fallback), Hinglish (replies in the
user's language, the yes-detector understands it), group orders (`/g/<code>` link, guests need no
account, every dish is checked against the host's profile, host checks out into a normal cart
that still needs preview + yes), time-of-day and weather suggestions (Open-Meteo, cached, with a
graceful fallback).

## Data model

| Table | Holds |
|---|---|
| `users` | account, diet, allergens, city, default budget |
| `addresses` | one delivery address per user |
| `restaurants` | city, cuisine, open/closed, ETA, location; some descriptions carry injected text on purpose |
| `dishes` | restaurant, price, veg type, allergens, spice level, rating |
| `carts`, `cart_items` | one open cart per user, single restaurant |
| `order_confirmations` | one-use preview ids: cart hash, total, expiry |
| `orders`, `order_items` | placed orders with planned stage times and a status |
| `user_memories` | tastes a user asked Genie to remember |
| `group_orders`, `group_items` | shared baskets: a code, a host, guest names, dishes |

## Trade-offs

- **One service, not three.** REST, MCP and the agent share a process and a database. Simple to
  deploy and keeps the rules in one place; the cost is that one free instance serves everything.
- **Rules in code over prompts.** Slower to build and sometimes blunt (a refusal instead of a
  clever workaround), but a model cannot be talked out of them.
- **Simulated delivery, derived from the clock.** Status is computed from planned times, so it is
  correct even if the background loop is resting. The loop only queries the database while an
  order may be in flight, which lets the scale-to-zero free database sleep.
- **In-memory chat sessions.** Fast and simple; a restart forgets the conversation (orders,
  carts and memories live in Postgres).
- **Free LLM tiers.** Zero cost, but rate limited (Gemini 20 requests a day, Groq 100 a day on
  `gpt-oss-120b`), so evals run in batches and two providers back each other up.
- **Not built:** a spice-level control and an email sign-in screen in the web app; the API already
  supports both.

## Provider failover
Gemini and Groq are both tried (`LLM_PRIMARY` picks the first). A rate-limited model is skipped
for 45 s. Tool calls written by a different provider are flattened to text before Gemini sees them
(Gemini rejects foreign function calls without its `thought_signature`).

## Evals
`python -m app.evals.run` runs the 40 sample intents through the real HTTP API, reads back the
cart/previews/orders, and reports task success, constraint violations, tool calls, latency and
cost (see `backend/EVALS.md`).
