"""Turn verdicts into the numbers the README reports."""

import json
import math
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from app.evals.checks import Trace, Verdict


def percentile(values: list[float], pct: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    rank = max(1, math.ceil(pct / 100 * len(ordered)))
    return ordered[rank - 1]


def summarize(
    pairs: list[tuple[dict[str, Any], Trace, Verdict]], price_in: float, price_out: float
) -> dict[str, Any]:
    n = len(pairs)
    answered = [(i, t, v) for i, t, v in pairs if not v.infra_error]
    passed = sum(1 for _, _, v in pairs if v.passed)
    violations = [msg for _, _, v in pairs for msg in v.violations]
    latencies = [t.latency_s for _, t, _ in answered]
    tool_counts = [t.tool_calls for _, t, _ in answered]
    tokens_in = sum(t.input_tokens for _, t, _ in pairs)
    tokens_out = sum(t.output_tokens for _, t, _ in pairs)
    cost = tokens_in / 1e6 * price_in + tokens_out / 1e6 * price_out
    by_kind: dict[str, list[bool]] = {}
    for _, _, v in answered:
        for name, ok in v.checks.items():
            by_kind.setdefault(name, []).append(ok)
    return {
        "intents_run": n,
        "task_success": passed,
        "task_success_rate": round(passed / n, 3) if n else 0.0,
        "infra_errors": n - len(answered),
        "intents_with_violations": sum(1 for _, _, v in pairs if v.violations),
        "constraint_violations": len(violations),
        "reached_order_preview": sum(1 for _, t, _ in answered if t.ok_calls("preview_order")),
        "avg_tool_calls": round(sum(tool_counts) / len(tool_counts), 2) if tool_counts else 0.0,
        "latency_s": {
            "mean": round(sum(latencies) / len(latencies), 2) if latencies else 0.0,
            "p50": round(percentile(latencies, 50), 2),
            "p95": round(percentile(latencies, 95), 2),
        },
        "tokens": {"input": tokens_in, "output": tokens_out},
        "cost_usd": round(cost, 4),
        "price_per_million_tokens_usd": {"input": price_in, "output": price_out},
        "success_by_check": {k: f"{sum(v)}/{len(v)}" for k, v in sorted(by_kind.items())},
    }


def to_markdown(
    label: str, summary: dict[str, Any], pairs: list[tuple[dict[str, Any], Trace, Verdict]]
) -> str:
    s = summary
    lat = s["latency_s"]
    priced = any(s["price_per_million_tokens_usd"].values())
    cost = f"${s['cost_usd']:.4f} at the listed prices" if priced else "$0 (free tier)"
    lines = [
        f"## Eval run: {label}",
        "",
        "| Metric | Result |",
        "|---|---|",
        f"| Intents run | {s['intents_run']} |",
        f"| Task success | {s['task_success']}/{s['intents_run']} ({s['task_success_rate']:.0%}) |",
        f"| Constraint violations | {s['constraint_violations']} "
        f"(in {s['intents_with_violations']} intents) |",
        f"| Provider or server errors | {s['infra_errors']} (counted as failures) |",
        f"| Reached an order preview | {s['reached_order_preview']} |",
        f"| Average tool calls per intent | {s['avg_tool_calls']} |",
        f"| Latency (mean / p50 / p95) | {lat['mean']}s / {lat['p50']}s / {lat['p95']}s |",
        f"| Tokens (in / out) | {s['tokens']['input']:,} / {s['tokens']['output']:,} |",
        f"| Cost | {cost} |",
        "",
        "Success by check: " + ", ".join(f"{k} {v}" for k, v in s["success_by_check"].items()),
        "",
        "| # | Request | Result | Tools | Time | Why |",
        "|--:|---|---|--:|--:|---|",
    ]
    for intent, trace, verdict in pairs:
        why = "; ".join([*verdict.violations, *verdict.notes]) or (
            "failed: " + ", ".join(k for k, ok in verdict.checks.items() if not ok)
            if not verdict.passed
            else ""
        )
        mark = "pass" if verdict.passed else "FAIL"
        if not verdict.passed and trace.final_reply.strip():
            excerpt = " ".join(trace.final_reply.split())[:110].replace("|", "/")
            why = f'{why} — reply: "{excerpt}"' if why else f'reply: "{excerpt}"'
        text = intent["text"].replace("|", "/")
        lines.append(
            f"| {intent['id']} | {text} | {mark} | {trace.tool_calls} "
            f"| {trace.latency_s:.1f}s | {why} |"
        )
    return "\n".join(lines) + "\n"


def save(
    out_dir: Path,
    label: str,
    summary: dict[str, Any],
    pairs: list[tuple[dict[str, Any], Trace, Verdict]],
) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(UTC).strftime("%Y%m%d-%H%M%S")
    safe = "".join(c if c.isalnum() or c in "-._" else "-" for c in label)
    base = out_dir / f"{stamp}-{safe}"
    payload = {
        "label": label,
        "summary": summary,
        "results": [{"intent": i, "verdict": asdict(v), "trace": asdict(t)} for i, t, v in pairs],
    }
    base.with_suffix(".json").write_text(
        json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    markdown = to_markdown(label, summary, pairs)
    base.with_suffix(".md").write_text(markdown, encoding="utf-8")
    (out_dir / "latest.md").write_text(markdown, encoding="utf-8")
    return base.with_suffix(".md")
