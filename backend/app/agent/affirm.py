"""Did the user just say "yes"? Decided by code, never by the LLM.

Deliberately strict: only short messages made entirely of agreement words count. Anything
extra ("yes but add a coke", "ok no wait") is NOT a yes, and the agent has to deal with the
change first. English and Hinglish both work.
"""

import re

# At least one of these must appear.
_YES = {
    "yes", "y", "yeah", "yep", "yup", "ya", "yea", "yess", "sure", "ok", "okay", "k", "kk",
    "confirm", "confirmed", "proceed", "absolutely", "definitely", "correct", "done",
    "haan", "han", "haa", "ha", "hanji", "bilkul", "theek", "thik", "sahi",
    "kardo", "krdo", "karo",
}  # fmt: skip
# These are allowed around a yes but do not count as a yes on their own.
_FILLER = {
    "please", "pls", "plz", "go", "ahead", "place", "it", "the", "order", "do", "that", "this",
    "now", "is", "good", "fine", "right", "sounds", "looks", "great", "perfect", "kar", "hai",
    "ji", "bhai", "sir", "thanks", "thank", "you", "and", "then", "also", "so", "ho", "gaya",
    "chalega", "chalo", "lets", "let", "s", "i", "confirm", "want", "to", "my",
}  # fmt: skip
# Whole-message phrases that are a yes without a "yes" word.
_PHRASES = re.compile(
    r"(?:please )?(?:go ahead|place it|place the order|place order|order it|do it|"
    r"order kar do|place kar do|kar do|chalo|lets go|let s go)(?: please)?"
)
# Any of these anywhere means "not a plain yes".
_NO = {
    "no", "not", "dont", "don", "nahi", "nahin", "nope", "cancel", "wait", "stop", "mat", "ruko",
    "change", "instead", "but", "add", "remove", "without", "more", "less", "except", "only",
    "actually", "hold", "later", "kya", "what", "why", "how", "which",
}  # fmt: skip

_CANCEL = re.compile(r"\b(?:cancel|radd|rad kar|nahi chahiye|mat bhejo|mat bhejna)\b")


def _words(text: str) -> list[str]:
    text = text.lower().replace("👍", " yes ").replace("✅", " yes ")
    text = text.replace("'", "").replace("’", "")
    return re.findall(r"[a-z]+", text)


def is_affirmative(text: str) -> bool:
    words = _words(text)
    if not words or len(words) > 8 or "?" in text:
        return False
    if any(w in _NO for w in words):
        return False
    if not all(w in _YES or w in _FILLER for w in words):
        return False
    return any(w in _YES for w in words) or _PHRASES.fullmatch(" ".join(words)) is not None


def wants_cancel(text: str) -> bool:
    """True if the user's latest message asks for an order to be cancelled."""
    return _CANCEL.search(text.lower()) is not None


# The model wrote its own "order summary" and asks to place it. A real preview is only ever
# produced by the preview_order tool, so text like this without that call is a fake.
_ASKS_TO_PLACE = re.compile(
    r"place (?:this|the|your|my) order|should i place|shall i place|want me to place|"
    r"order preview|reply\W{0,4}(?:with\W{0,3})?yes|say\W{0,3}yes|please confirm|"
    r"confirm (?:the|this|your) order|order place kar|place kar"
)


def looks_like_order_confirmation(text: str) -> bool:
    return bool(_ASKS_TO_PLACE.search(text.lower().replace("’", "'")))
