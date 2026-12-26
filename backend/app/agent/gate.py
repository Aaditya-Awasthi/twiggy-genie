"""The order gate: the agent's own, code-level guardrails around ordering.

The MCP server already refuses a place_order without a valid confirmation id. This gate adds
rules about the CONVERSATION, which the server cannot see:

  1. place_order only after the user has SEEN a preview, in an earlier turn.
  2. ...and only if the user's latest message is a plain "yes" (decided in code).
  3. Above Rs 2000 the user must say yes TWICE: once to the preview, once more after we ask
     again for the exact total. The code (not the model) then supplies confirmed_total.
  4. Any cart change throws the preview away, so a stale "yes" can never place a new cart.
  5. cancel_order only when the user's latest message asks to cancel.

The model can ask for any of these tools whenever it likes. The gate decides if it happens.
"""

from dataclasses import dataclass
from typing import Any

from app.agent.affirm import is_affirmative, wants_cancel
from app.agent.mcp_tools import ToolOutcome, error_outcome

CART_CHANGING = {"add_to_cart", "update_cart_item", "clear_cart"}


@dataclass
class PendingPreview:
    confirmation_id: str
    total: int
    needs_reconfirm: bool  # total is above Rs 2000
    preview_turn: int
    reconfirm_turn: int | None = None  # the turn in which we asked for the second yes


@dataclass
class Decision:
    allowed: bool
    args: dict[str, Any]
    refusal: ToolOutcome | None = None


class OrderGate:
    def __init__(self) -> None:
        self.turn = 0
        self.user_text = ""
        self.user_yes = False
        self.pending: PendingPreview | None = None
        self.cart_changed_since_preview = False
        self.nudged_turn = -1
        self.cart_changed_turn = -1
        self.auto_previewed_turn = -1

    # ----- called by the agent loop -----

    def start_turn(self, user_text: str) -> None:
        self.turn += 1
        self.user_text = user_text
        self.user_yes = is_affirmative(user_text)

    def authorize(self, name: str, args: dict[str, Any]) -> Decision:
        if name == "cancel_order" and not wants_cancel(self.user_text):
            return self._refuse(
                name,
                "gate_cancel_not_requested",
                "The user has not asked to cancel. Ask them first; cancel only after they say so.",
            )
        if name != "place_order":
            return Decision(True, args)

        p = self.pending
        if p is None:
            return self._refuse(
                name,
                "gate_no_preview",
                "No preview has been shown. Call preview_order, show the summary to the user "
                "and wait for their yes.",
            )
        if args.get("confirmation_id") != p.confirmation_id:
            return self._refuse(
                name,
                "gate_wrong_confirmation",
                "That is not the confirmation id of the latest preview. Use the latest one.",
            )
        if p.preview_turn >= self.turn:
            return self._refuse(
                name,
                "gate_preview_not_shown_yet",
                "The user has not seen this preview yet. Show it, end your turn and wait.",
            )
        if not self.user_yes:
            return self._refuse(
                name,
                "gate_needs_user_yes",
                "The user's latest message is not a clear yes. Do not place the order. "
                "Answer what they said, or ask them to confirm.",
            )
        if p.needs_reconfirm:
            if p.reconfirm_turn is None:
                p.reconfirm_turn = self.turn
                return self._refuse(
                    name,
                    "gate_reconfirm_required",
                    f"This order is Rs {p.total}, above Rs 2000. Ask the user once more, "
                    f"stating the exact total Rs {p.total}, and wait for a new yes.",
                )
            if p.reconfirm_turn >= self.turn:
                return self._refuse(
                    name,
                    "gate_reconfirm_required",
                    f"Wait for the user's answer to the Rs {p.total} question.",
                )
        final: dict[str, Any] = {"confirmation_id": p.confirmation_id}
        if p.needs_reconfirm:
            final["confirmed_total"] = p.total  # supplied by code, never by the model
        return Decision(True, final)

    def _unpreviewed_this_turn(self) -> bool:
        return self.cart_changed_since_preview and self.cart_changed_turn == self.turn

    def needs_preview_nudge(self, reply: str) -> bool:
        """The turn is ending with a changed cart the user has not seen a real preview of.

        A preview must come from the preview_order tool (it carries the confirmation id), never
        from the model's own words. Once per turn, the loop sends the model back to do it.
        """
        return self._unpreviewed_this_turn() and self.nudged_turn != self.turn

    def mark_nudged(self) -> None:
        self.nudged_turn = self.turn

    def needs_auto_preview(self) -> bool:
        """The model was reminded and still did not call preview_order: the code does it."""
        return (
            self._unpreviewed_this_turn()
            and self.nudged_turn == self.turn
            and self.auto_previewed_turn != self.turn
        )

    def mark_auto_previewed(self) -> None:
        self.auto_previewed_turn = self.turn

    def record(self, name: str, outcome: ToolOutcome) -> None:
        if not outcome.ok:
            return
        if name == "preview_order":
            self.cart_changed_since_preview = False
        elif name in CART_CHANGING:
            self.cart_changed_since_preview = True
            self.cart_changed_turn = self.turn
        elif name == "place_order":
            self.cart_changed_since_preview = False
        if name == "preview_order" and outcome.data:
            self.pending = PendingPreview(
                confirmation_id=outcome.data["confirmation_id"],
                total=outcome.data["total"],
                needs_reconfirm=bool(outcome.data.get("needs_total_reconfirmation")),
                preview_turn=self.turn,
            )
        elif name in CART_CHANGING or name == "place_order":
            self.pending = None  # the cart is not what the user saw any more

    # ----- helpers -----

    @staticmethod
    def _refuse(name: str, code: str, message: str) -> Decision:
        return Decision(False, {}, error_outcome(name, code, message, blocked=True))
