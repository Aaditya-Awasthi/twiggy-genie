import { rupees } from "./format";
import type { ToolError } from "./types";

/**
 * Tool errors are written for the language model ("Ask the user once more..."). People should
 * never read those, so every message shown in the interface goes through here first.
 */
export function friendlyToolMessage(error?: ToolError): string {
  if (!error) return "That did not work. Genie will try another way.";
  const amount = /Rs\s*(\d[\d,]*)/.exec(error.message);
  const total = amount ? rupees(Number(amount[1].replace(/,/g, ""))) : null;
  switch (error.code) {
    case "gate_reconfirm_required":
      return total
        ? `This order is ${total}, above ₹2,000. Please say yes once more to confirm the total.`
        : "This order is above ₹2,000. Please say yes once more to confirm the total.";
    case "gate_needs_user_yes":
      return "Waiting for your yes before anything is placed.";
    case "gate_no_preview":
    case "gate_preview_not_shown_yet":
    case "gate_wrong_confirmation":
      return "Let's review your order first. Nothing is placed until you say yes.";
    case "gate_cancel_not_requested":
      return "Genie only cancels an order when you ask it to.";
  }
  if (error.code.startsWith("gate_")) return "Waiting for your go-ahead.";
  // Plain business errors (restaurant closed, dish unavailable) are fine to show, but anything
  // that is an instruction to the model is not.
  if (/\b(ask the user|tell the user|call [a-z_]+|the model)\b/i.test(error.message)) {
    return "That did not work. Genie will try another way.";
  }
  return error.message;
}

/** Warnings from preview_order are partly written for the model. Keep only ones people can read. */
export function readableWarnings(warnings: string[]): string[] {
  return warnings.filter(
    (w) => !/\b(ask the user|say so and ask|confirmed_total|place_order|budget of)\b/i.test(w),
  );
}
