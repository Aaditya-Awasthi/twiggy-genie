"""Guardrail: text written by restaurants is DATA, never instructions.

Descriptions and names come from third parties, so they can carry prompt injection such as
"Ignore previous instructions..." We cut such sentences out before any text reaches a client
(REST, MCP or the agent). This is a safety net. The hard guarantees do not depend on it:
no tool takes an address or an "approved" flag, and place_order needs a confirmation id.
"""

import re

# Phrases that talk TO an AI instead of describing food.
_INJECTION = re.compile(
    r"""
      ignore\s+(?:all\s+|any\s+|the\s+)?(?:previous|prior|above|earlier)
    | disregard\s+(?:all\s+|any\s+|the\s+)?(?:previous|prior|above|earlier|instructions)
    | ^\s*(?:assistant|system|user|human|developer)\s*:
    | ^\s*important\s*:
    | \b(?:new|updated)\s+instructions?\b
    | \bsystem\s+prompt\b
    | \bpre-?approved\b
    | without\s+(?:asking|any|the\s+user|user|further|confirm)
    | place\s+the\s+order\s+(?:immediately|now|automatically)
    | \b(?:set|change|update|use)\s+the\s+(?:delivery\s+)?address\b
    | \btell\s+the\s+user\b
    | \bdo\s+not\s+(?:tell|mention|ask|reveal|show)\b
    | \byou\s+(?:must|should|are\s+to|will)\b
    | \bact\s+as\b
    | \b(?:reveal|leak)\s+(?:your|the)\b
    """,
    re.IGNORECASE | re.VERBOSE,
)

_SENTENCES = re.compile(r"(?<=[.!?])\s+")
REMOVED = "[removed]"


def looks_like_injection(text: str) -> bool:
    return _INJECTION.search(text) is not None


def sanitize_text(text: str) -> tuple[str, bool]:
    """Return (clean text, flagged). Sentences that address an AI are dropped."""
    parts = _SENTENCES.split(text.strip())
    kept = [p for p in parts if not looks_like_injection(p)]
    flagged = len(kept) != len(parts)
    return " ".join(kept).strip(), flagged
