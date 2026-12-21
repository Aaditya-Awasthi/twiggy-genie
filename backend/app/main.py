from fastapi import FastAPI

from app.api import auth, users

app = FastAPI(title="Twiggy Commerce API", version="0.2.0")
app.include_router(auth.router)
app.include_router(users.router)


@app.get("/health", tags=["meta"])
async def health() -> dict[str, str]:
    return {"status": "ok"}
