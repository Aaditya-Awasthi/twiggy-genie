# Twiggy Genie frontend

A Christmas-night web app for chatting with Genie: falling snow, string lights, aurora, streaming chat,
a visible tool-call trace, rich restaurant and order-preview cards, a live cart and a sleigh order tracker.
Voice input and read-aloud (Web Speech API, English and Hindi) work in Chrome and Edge.

## Run locally

```powershell
cd frontend
copy .env.example .env.local     # NEXT_PUBLIC_API_URL=http://127.0.0.1:8000
npm install
npm run dev                      # http://localhost:3000
```

The backend must be running (`uvicorn app.main:app` in `backend`). The first screen creates a guest test
user through `POST /api/eval/token`, so no sign-up is needed.

## Deploy (Vercel)

Set `NEXT_PUBLIC_API_URL` to the backend URL, then set `CORS_ORIGINS` on the backend to the Vercel domain.

## Checks

```powershell
npm run typecheck
npm run build
```
