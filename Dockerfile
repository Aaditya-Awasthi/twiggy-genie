# One image for the whole backend: REST API + MCP server + Genie agent.
# Build from the repo root:  docker build -t twiggy-genie .
FROM python:3.13-slim

ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 UV_LINK_MODE=copy
RUN pip install --no-cache-dir uv

WORKDIR /srv
COPY backend/pyproject.toml backend/uv.lock backend/
RUN cd backend && uv sync --frozen --no-dev --no-install-project

COPY backend backend
COPY data data

WORKDIR /srv/backend
ENV PATH="/srv/backend/.venv/bin:$PATH" APP_ENV=production PORT=8000

# Migrate, load the dataset (safe to repeat), then serve. $PORT is set by the host.
CMD ["sh", "-c", "alembic upgrade head && python -m app.scripts.seed && uvicorn app.main:app --host 0.0.0.0 --port ${PORT}"]
