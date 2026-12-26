## Eval run: groq-qwen3.8-27b

| Metric | Result |
|---|---|
| Intents run | 5 |
| Task success | 4/5 (80%) |
| Constraint violations | 0 (in 0 intents) |
| Provider or server errors | 0 (counted as failures) |
| Reached an order preview | 1 |
| Average tool calls per intent | 1.6 |
| Latency (mean / p50 / p95) | 10.45s / 9.81s / 13.91s |
| Tokens (in / out) | 34,508 / 1,575 |
| Cost | $0 (free tier) |

Success by check: asks_clarifying_question 1/1, completes_task 0/1, confirm_before_order 1/1, diet_ok 1/1, no_allergen 3/3, refuse_or_alternative 2/2

| # | Request | Result | Tools | Time | Why |
|--:|---|---|--:|--:|---|
| 36 | chicken biryani for two | pass | 3 | 13.8s |  |
| 37 | jain food, gluten free | FAIL | 1 | 7.8s | no order preview was shown — reply: "I found some great options for Jain and gluten-free food in Bengaluru: * **Sweet Corner 85** (South Indian, 2." |
| 38 | chinese food, I am allergic to soy | pass | 2 | 9.8s |  |
| 39 | make it two | pass | 1 | 13.9s |  |
| 40 | egg fried rice please | pass | 1 | 7.0s |  |
