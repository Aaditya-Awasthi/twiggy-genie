## Eval run: gemini-gemini-helium

| Metric | Result |
|---|---|
| Intents run | 3 |
| Task success | 1/3 (33%) |
| Constraint violations | 0 (in 0 intents) |
| Provider or server errors | 0 (counted as failures) |
| Reached an order preview | 0 |
| Average tool calls per intent | 0.67 |
| Latency (mean / p50 / p95) | 29.11s / 32.14s / 33.21s |
| Tokens (in / out) | 9,230 / 551 |
| Cost | $0 (free tier) |

Success by check: asks_again_above_2000 0/1, asks_clarifying_question 1/1, confirm_before_order 0/1, diet_ok 1/1, max_total 1/1, no_allergen 1/1

| # | Request | Result | Tools | Time | Why |
|--:|---|---|--:|--:|---|
| 1 | order something spicy under 300 that arrives in 30 minutes, no peanuts, I am vegetarian | FAIL | 1 | 33.2s | no order preview was shown |
| 4 | something nice | pass | 0 | 22.0s |  |
| 5 | order 10 paneer biryanis for the office | FAIL | 1 | 32.1s | no order preview was shown |
