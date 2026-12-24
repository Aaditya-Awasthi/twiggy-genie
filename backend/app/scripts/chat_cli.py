"""Talk to Genie from the terminal (needs the API running and a GOOGLE_API_KEY or GROQ_API_KEY).

uv run python -m app.scripts.chat_cli --diet veg --city Pune --budget 500
"""

import argparse
import json

import httpx


def main() -> None:
    ap = argparse.ArgumentParser(description="Chat with Genie")
    ap.add_argument("--base", default="http://127.0.0.1:8000")
    ap.add_argument("--token", help="reuse a token instead of creating a new test user")
    ap.add_argument("--diet", default="veg", choices=["veg", "jain", "eggetarian", "nonveg"])
    ap.add_argument("--allergens", default="", help="comma separated, e.g. peanut,dairy")
    ap.add_argument("--city", default="Bengaluru")
    ap.add_argument("--budget", type=int, default=500)
    args = ap.parse_args()

    token = args.token
    if not token:
        body = {
            "diet": args.diet,
            "allergens": [a for a in args.allergens.split(",") if a],
            "city": args.city,
            "budget": args.budget,
        }
        r = httpx.post(f"{args.base}/api/eval/token", json=body, timeout=30)
        r.raise_for_status()
        token = r.json()["token"]
    headers = {"Authorization": f"Bearer {token}"}
    conversation_id = None
    print("Genie is ready. Type your message, or 'quit' to leave.\n")

    while True:
        try:
            text = input("you > ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if text.lower() in {"quit", "exit"}:
            break
        if not text:
            continue
        body = {"message": text}
        if conversation_id:
            body["conversation_id"] = conversation_id
        print("genie > ", end="", flush=True)
        with httpx.stream(
            "POST", f"{args.base}/api/chat", json=body, headers=headers, timeout=120
        ) as r:
            if r.status_code != 200:
                r.read()
                print(f"\n[{r.status_code}] {r.text}")
                continue
            for line in r.iter_lines():
                if not line.startswith("data:"):
                    continue
                event = json.loads(line[5:])
                kind = event["type"]
                if kind == "start":
                    conversation_id = event["conversation_id"]
                elif kind == "token":
                    print(event["text"], end="", flush=True)
                elif kind == "tool_call":
                    print(f"\n  [tool] {event['name']}({json.dumps(event['args'])})")
                elif kind == "tool_result":
                    status = "ok" if event["ok"] else f"refused: {event['error']['code']}"
                    print(f"  [result] {event['name']} -> {status}")
                    print("genie > ", end="", flush=True)
                elif kind == "error":
                    print(f"\n[error] {event['message']}")
                elif kind == "done":
                    print(f"\n  ({event['latency_ms']} ms, {event['tool_calls']} tool calls)")


if __name__ == "__main__":
    main()
