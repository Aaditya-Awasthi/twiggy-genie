# Twiggy Genie

A food-ordering assistant: a small Twiggy commerce backend, a **remote MCP server**, and **Genie**,
a web agent that uses the same MCP tools. Christmas-themed, with streaming chat, a visible tool
trace, a live cart and live order tracking.

- **Backend + MCP:** FastAPI, Postgres, MCP at `/mcp` (Streamable HTTP, bearer auth)
- **Agent:** LangGraph, Gemini + Groq with failover, guardrails in code
- **Web:** Next.js 16 / React 19 / Tailwind
- Deep dive: [ARCHITECTURE.md](ARCHITECTURE.md) · evals: [backend/EVALS.md](backend/EVALS.md)

## Get a test token (for the MCP server)

```bash
curl -X POST https://<your-backend>/api/eval/token \
  -H "Content-Type: application/json" \
  -d '{"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":500}'
# {"token":"eyJ..."}
```
Each call creates a fresh user. Use the token as `Authorization: Bearer <token>`.
`diet` is `veg | jain | eggetarian | nonveg`; cities: Bengaluru, Mumbai, Delhi, Hyderabad, Pune, Chennai.

**MCP endpoint:** `https://<your-backend>/mcp`. Try it with the MCP Inspector:
```bash
npx @modelcontextprotocol/inspector
# Transport: Streamable HTTP · URL: https://<your-backend>/mcp
# Header: Authorization = Bearer <token>
```
Tools: `search_restaurants, get_menu, add_to_cart, view_cart, preview_order, place_order,
track_order, cancel_order` (+ `update_cart_item, clear_cart, save_preference, list_preferences`).
`place_order` needs the `confirmation_id` returned by `preview_order`.

## Run locally

```powershell
docker compose up -d                      # Postgres on 127.0.0.1:5433
cd backend
# create backend\.env with: GROQ_API_KEY=... GOOGLE_API_KEY=... LLM_PRIMARY=groq GROQ_MODEL=openai/gpt-oss-120b
uv sync
uv run alembic upgrade head
uv run python -m app.scripts.seed         # 120 restaurants, 3,000 dishes
uv run uvicorn app.main:app --reload      # http://127.0.0.1:8000/docs

cd ../frontend
npm install
npm run dev                               # http://localhost:3000
```
Tests: `cd backend; uv run pytest -q` · lint: `uv run ruff check .`

## Deploy (all free)

1. **Database:** create a free project on [Neon](https://neon.tech), copy the connection string.
2. **Backend:** [Render](https://render.com) → New → Blueprint → this repo (`render.yaml`). Set
   `DATABASE_URL` (the Neon string as is), `GROQ_API_KEY`, `GOOGLE_API_KEY`, and `CORS_ORIGINS`
   (your Vercel URL). `JWT_SECRET` is generated. The container migrates and seeds on start.
3. **Frontend:** [Vercel](https://vercel.com) → import the repo, root directory `frontend`, env
   `NEXT_PUBLIC_API_URL=https://<your-render-service>.onrender.com`.
4. Check: `GET https://<backend>/health`, then get a test token (above).

Free Render services sleep when idle: open `/health` once before a demo.

## What Genie does

- Searches, builds a cart and **always shows a cart preview, then waits for "yes"**.
- Never adds a dish with your allergen or against your diet; asks again above ₹2,000.
- Ignores instructions hidden in restaurant text.
- Remembers tastes (Memory button or "remember I like extra spicy"), suggests food for the time
  of day and weather, speaks Hinglish, takes voice input, pushes live order updates, and runs
  **group orders** (Group button: share a link, friends pick, you check out).

## Evals (M6)

```powershell
cd backend
uv run python -m app.evals.run --only 1,2,3,4,5 --delay 45 --retries 3 --retry-wait 60 --label groq-gpt-oss-120b
```
Runs sample intents end to end over HTTP and reports task success, constraint violations, average
tool calls, latency and cost. Full reports are in `backend/evals/results/`.

| Model | Intents | Task success | Constraint violations | Avg tool calls | Latency (mean) | Cost |
|---|---|---|---|---|---|---|
| _fill in from `backend/evals/results/*.md`_ | | | | | | $0 (free tier) |

Notes: the free tiers are rate limited, so runs are batched. Failures we found and fixed are
described in [backend/EVALS.md](backend/EVALS.md) (fake in-text previews, an unreachable intent
whose dish Pune does not sell, a provider fallback bug).

## Bonus features
Voice input · Hinglish · group orders via shared link · time-of-day and weather suggestions.
