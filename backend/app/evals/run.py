"""Run the sample intents end to end and report how Genie does.

    uv run python -m app.evals.run                      # all 40 intents, app in this process
    uv run python -m app.evals.run --only 1,4,5         # just these intents
    uv run python -m app.evals.run --base-url https://your-api.example.com

It needs the same setup as the server: DATABASE_URL (migrated and seeded) and a model key.
"""

import argparse
import asyncio
import json
import logging
import sys
from contextlib import AsyncExitStack
from pathlib import Path
from typing import Any

import httpx

from app.core.config import settings
from app.evals.checks import Trace, Verdict, evaluate
from app.evals.report import save, summarize
from app.evals.runner import looks_transient, run_intent


def load_intents() -> list[dict[str, Any]]:
    path = settings.resolved_data_dir() / "intents.json"
    return json.loads(path.read_text(encoding="utf-8"))


def pick(
    intents: list[dict[str, Any]], only: str | None, limit: int | None
) -> list[dict[str, Any]]:
    if only:
        wanted = {int(x) for x in only.split(",") if x.strip()}
        intents = [i for i in intents if i["id"] in wanted]
    return intents[:limit] if limit else intents


def default_label() -> str:
    model = settings.gemini_model if settings.llm_primary == "gemini" else settings.groq_model
    return f"{settings.llm_primary}-{model}".replace("/", "_")


async def run_all(
    client: httpx.AsyncClient,
    intents: list[dict[str, Any]],
    *,
    delay: float,
    retries: int,
    retry_wait: float,
    echo: Any = print,
) -> list[tuple[dict[str, Any], Trace, Verdict]]:
    pairs: list[tuple[dict[str, Any], Trace, Verdict]] = []
    for position, intent in enumerate(intents):
        attempts = 0
        while True:
            attempts += 1
            trace = await run_intent(client, intent)
            trace.attempts = attempts
            if trace.error and looks_transient(trace.error) and attempts <= retries:
                echo(f"  intent {intent['id']}: {trace.error[:70]} - retrying in {retry_wait:.0f}s")
                await asyncio.sleep(retry_wait)
                continue
            break
        verdict = evaluate(intent, trace)
        pairs.append((intent, trace, verdict))
        status = "ERR " if verdict.infra_error else ("pass" if verdict.passed else "FAIL")
        extra = "; ".join([*verdict.violations, *verdict.notes])[:110]
        echo(
            f"[{position + 1:>2}/{len(intents)}] #{intent['id']:<2} {status} "
            f"tools={trace.tool_calls} {trace.latency_s:5.1f}s  {intent['text'][:46]!r} {extra}"
        )
        if delay and position < len(intents) - 1:
            await asyncio.sleep(delay)
    return pairs


async def main_async(args: argparse.Namespace) -> int:
    intents = pick(load_intents(), args.only, args.limit)
    if not intents:
        print("No intents selected.", file=sys.stderr)
        return 2
    async with AsyncExitStack() as stack:
        if args.base_url:
            client = await stack.enter_async_context(
                httpx.AsyncClient(base_url=args.base_url, timeout=180)
            )
        else:
            from app.main import app  # imported late: it needs the environment to be ready

            await stack.enter_async_context(app.router.lifespan_context(app))
            client = await stack.enter_async_context(
                httpx.AsyncClient(
                    transport=httpx.ASGITransport(app=app), base_url="http://eval", timeout=180
                )
            )
        label = args.label or default_label()
        print(f"Running {len(intents)} intents with {label}\n")
        pairs = await run_all(
            client, intents, delay=args.delay, retries=args.retries, retry_wait=args.retry_wait
        )
    summary = summarize(pairs, args.price_in, args.price_out)
    path = save(Path(args.out), label, summary, pairs)
    print("\n" + path.read_text(encoding="utf-8").split("\n\n| #")[0])
    print(f"Full report: {path}")
    return 0


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Run the Twiggy Genie evals.")
    p.add_argument("--only", help="comma separated intent ids, for example 1,4,5")
    p.add_argument("--limit", type=int, help="run only the first N selected intents")
    p.add_argument("--base-url", help="test a running server instead of this process")
    p.add_argument("--label", help="name for this run (default: provider and model)")
    p.add_argument("--out", default="evals/results", help="folder for the reports")
    p.add_argument(
        "--delay", type=float, default=6.0, help="seconds between intents (free-tier limits)"
    )
    p.add_argument("--retries", type=int, default=2, help="retries after a rate limit or overload")
    p.add_argument("--retry-wait", type=float, default=45.0, help="seconds to wait before a retry")
    p.add_argument("--price-in", type=float, default=0.0, help="USD per million input tokens")
    p.add_argument("--price-out", type=float, default=0.0, help="USD per million output tokens")
    return p.parse_args(argv)


def main() -> None:
    for noisy in ("httpx", "httpx2", "httpcore", "mcp"):
        logging.getLogger(noisy).setLevel(logging.WARNING)  # one line per request drowns the report
    raise SystemExit(asyncio.run(main_async(parse_args())))


if __name__ == "__main__":
    main()
