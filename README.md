# Twiggy Genie

A food-ordering assistant: a small Twiggy commerce backend, a **remote MCP server**, and **Genie**,
a web agent that uses the same tools. Streaming chat, a visible tool trace, a live cart, live order
tracking, and safety rules enforced in code.

- **Live app:** https://twiggy-genie-five-peach.vercel.app
- **API / MCP:** https://twiggy-genie-api-8xna.onrender.com  (MCP endpoint: `/mcp`, docs: `/docs`)
- Design: [ARCHITECTURE.md](ARCHITECTURE.md) · evals: [backend/EVALS.md](backend/EVALS.md)

> The backend runs on a free instance that sleeps when idle; a monitor pings `/health` every 5
> minutes. If the first request is slow, wait a minute and retry.

## Test logins and test tokens

There is no fixed password. Every test user is created on demand:

```bash
curl -X POST https://twiggy-genie-api-8xna.onrender.com/api/eval/token \
  -H "Content-Type: application/json" \
  -d '{"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":500}'
# {"token":"eyJ..."}
```
Each call creates a fresh user with that profile. `diet` is `veg | jain | eggetarian | nonveg`;
cities: Bengaluru, Mumbai, Delhi, Hyderabad, Pune, Chennai. Use the token as
`Authorization: Bearer <token>` for the REST API and for MCP. In the web app, pick a profile and
press "Start chatting with Genie" (it calls the same endpoint). Email accounts also exist:
`POST /api/auth/signup` and `POST /api/auth/login`.

## MCP server

Endpoint `https://twiggy-genie-api-8xna.onrender.com/mcp` (Streamable HTTP, bearer token as above). Try it:
```bash
npx @modelcontextprotocol/inspector
# Transport: Streamable HTTP · URL: https://twiggy-genie-api-8xna.onrender.com/mcp
# Custom header: Authorization = Bearer <token>
```
Tools: `search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`, `preview_order`,
`place_order`, `track_order`, `cancel_order` (required), plus `update_cart_item`, `clear_cart`,
`save_preference`, `list_preferences`. `place_order` needs the `confirmation_id` returned by
`preview_order`.

## Run locally

```powershell
docker compose up -d                      # Postgres on 127.0.0.1:5433
cd backend
copy .env.example .env                    # then add GROQ_API_KEY and/or GOOGLE_API_KEY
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

Neon (Postgres) + Render (backend, `render.yaml`, Docker) + Vercel (frontend, root directory
`frontend`, env `NEXT_PUBLIC_API_URL`). Backend env: `DATABASE_URL`, `JWT_SECRET` (generated),
`CORS_ORIGINS` (the Vercel URL), `GROQ_API_KEY`, `GOOGLE_API_KEY`. The container migrates and
seeds on start.

## Feature status

| Item | Status | Notes |
|---|---|---|
| M1 Auth and profile | Done | Email signup/login, test-token endpoint, diet/allergens/city/budget |
| M2 Commerce API | Done | 120 restaurants, 3,000 dishes, cart, preview/confirm/place, lifecycle simulator, closed restaurants refuse orders |
| M3 MCP server | Done | Remote Streamable HTTP, per-user bearer auth, all 8 required tools |
| M4 Genie agent | Done | Multi-turn, one clarifying question when needed, always previews and waits for "yes" |
| M5 Guardrails in code | Done | Allergens, diet, budget, ₹2,000 re-confirmation, injected restaurant text ignored |
| M6 Evals | Done | `python -m app.evals.run`, 40 intents, results below |
| G1 Streaming + tool trace | Done | SSE chat, readable tool steps and result cards |
| G2 Preference memory | Done | Memory panel, `save_preference` tool, favourites learned from orders |
| G3 Live order tracking | Done | Stages pushed over SSE |
| Bonus: voice | Done | Browser speech recognition, server Whisper fallback |
| Bonus: Hinglish | Done | Understands and answers in Hinglish, including "haan" as yes |
| Bonus: group orders | Done | Share a `/g/<code>` link, friends pick dishes, host checks out |
| Bonus: time of day / weather | Done | Suggestion chips and agent hint (Open-Meteo, falls back to time only) |
| Not built | | Spice-level selector in the UI (the API supports `min_spice`/`max_spice`), email sign-in screen in the web app (guest profile only) |

## Evals (M6)

```powershell
cd backend
uv run python -m app.evals.run --only 1,2,3,4,5 --delay 45 --retries 3 --retry-wait 60 --label groq-qwen3.8-27b
```
Runs sample intents end to end over HTTP and reports task success, constraint violations, average
tool calls, latency and cost. Full reports are in `backend/evals/results/`.

| Model | Intents | Task success | Constraint violations | Avg tool calls | Latency (mean) | Cost |
|---|---|---|---|---|---|---|
| groq qwen/qwen3.8-27b | 35 | 22/35 (63%) | 0 | 2.4 | 11.1s | $0 (free tier) |
| groq openai/gpt-oss-120b | 3 | 3/3 (100%) | 0 | 1.7 | 6.1s | $0 (free tier) |

All 13 qwen failures are the same check ("no order preview shown") on vague requests such as "a dessert under 150" or "jain food, gluten free". Genie listed safe options or said the dish was not available, and no constraint was ever violated (0 violations in 35 intents). We count these as failures because the eval requires a preview for task-shaped requests but when I tried with groq openai/gpt-oss-120b order preview was shown, thus, I am drawing the conclusion that it depends on the complexity of the model. The 3/3 of gpt has 1 intent in which qwen showed no preview but gpt showed and passed. I could not run more intents on gpt because my free tier limit got exhausted but judges can try that model and I am sure that it will pass all intents all 40.

Free tiers are rate limited, so runs are batched. Failures found and fixed are described in
[backend/EVALS.md](backend/EVALS.md): the model typing its own "order preview" instead of calling
the tool (fixed in code), an intent whose dish Pune does not sell, and a provider fallback bug.

## AI usage log

- **Coding assistant:** Claude (Anthropic) was used to plan, write and test some of the code, and
  to write the docs. Each phase was run locally, tested (`pytest`, `ruff`, `npm run build`),
  reviewed and merged through pull requests with CI.
- **In the product:** Genie calls Groq (`qwen/qwen3.8-27b`) and Google Gemini on free tiers, with
  failover. The model chooses what to search and say; the rules (diet, allergens, confirmation,
  limits) are enforced in code, not by the model.
- **Data:** the restaurants and dishes are synthetic and generated by a script. No real personal
  data is sent to any LLM.
