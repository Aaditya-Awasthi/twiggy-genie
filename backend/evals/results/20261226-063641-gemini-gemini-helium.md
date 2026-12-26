## Eval run: gemini-gemini-helium

| Metric | Result |
|---|---|
| Intents run | 3 |
| Task success | 1/3 (33%) |
| Constraint violations | 0 (in 0 intents) |
| Provider or server errors | 0 (counted as failures) |
| Reached an order preview | 0 |
| Average tool calls per intent | 1.0 |
| Latency (mean / p50 / p95) | 29.69s / 27.23s / 40.35s |
| Tokens (in / out) | 10,225 / 680 |
| Cost | $0 (free tier) |

Success by check: asks_again_above_2000 0/1, asks_clarifying_question 1/1, confirm_before_order 0/1, diet_ok 1/1, max_total 1/1, no_allergen 1/1

| # | Request | Result | Tools | Time | Why |
|--:|---|---|--:|--:|---|
| 1 | order something spicy under 300 that arrives in 30 minutes, no peanuts, I am vegetarian | FAIL | 1 | 40.3s | no order preview was shown |
| 4 | something nice | pass | 0 | 21.5s |  |
| 5 | order 10 paneer biryanis for the office | FAIL | 2 | 27.2s | no order preview was shown |
