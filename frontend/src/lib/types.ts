export type Diet = "veg" | "jain" | "eggetarian" | "nonveg";

export interface Profile {
  diet: Diet;
  allergens: string[];
  city: string;
  budget: number;
}

export interface Restaurant {
  id: string;
  name: string;
  city: string;
  cuisine: string;
  description: string;
  description_flagged: boolean;
  rating: number;
  price_band: number;
  open_hours: string;
  is_open: boolean;
  distance_km: number;
  travel_minutes: number;
}

export interface Dish {
  id: string;
  restaurant_id: string;
  name: string;
  veg_type: "veg" | "egg" | "nonveg";
  jain_friendly: boolean;
  spice_level: number;
  allergens: string[];
  price: number;
  prep_minutes: number;
  rating: number;
  eta_minutes: number;
  conflicts: string[];
}

export interface SearchHit {
  restaurant: Restaurant;
  eta_minutes: number;
  matching_dish_count: number;
  dishes: Dish[];
}

export interface SearchResult {
  count: number;
  results: SearchHit[];
  hint?: string | null;
}

export interface MenuResult {
  restaurant: Restaurant;
  dishes: Dish[];
  hidden_unsafe_count: number;
}

export interface CartLine {
  dish_id: string;
  name: string;
  unit_price: number;
  quantity: number;
  line_total: number;
  veg_type: string;
  spice_level: number;
  allergens: string[];
}

export interface Cart {
  restaurant: { id: string; name: string; is_open: boolean } | null;
  items: CartLine[];
  item_count: number;
  total: number;
  eta_minutes: number | null;
}

export interface Preview {
  confirmation_id: string;
  expires_at: string;
  restaurant: { id: string; name: string; is_open: boolean };
  items: CartLine[];
  total: number;
  eta_minutes: number;
  address: { line1: string; city: string };
  budget: number;
  over_budget: boolean;
  needs_total_reconfirmation: boolean;
  warnings: string[];
}

export type OrderStatus =
  | "PLACED"
  | "ACCEPTED"
  | "PREPARING"
  | "OUT_FOR_DELIVERY"
  | "DELIVERED"
  | "CANCELLED";

export interface Order {
  id: string;
  status: OrderStatus;
  restaurant_id: string;
  restaurant_name: string;
  items: { dish_id: string; name: string; unit_price: number; quantity: number; line_total: number }[];
  total: number;
  address: { line1: string; city: string };
  placed_at: string;
  eta_minutes: number;
  eta_remaining_minutes: number;
  cancellable: boolean;
  timeline: { status: OrderStatus; at: string }[];
}

export interface ToolError {
  code: string;
  message: string;
}

/** What the server streams while Genie works on one message. */
export type ChatEvent =
  | { type: "start"; conversation_id: string }
  | { type: "token"; text: string }
  | { type: "tool_call"; id: string; name: string; args: Record<string, unknown> }
  | {
      type: "tool_result";
      id: string;
      name: string;
      ok: boolean;
      blocked: boolean;
      data?: unknown;
      error?: ToolError;
    }
  | { type: "cart"; cart: Cart }
  | {
      type: "done";
      latency_ms: number;
      tool_calls: number;
      input_tokens: number;
      output_tokens: number;
    }
  | { type: "error"; message: string };

export const DIETS: { id: Diet; label: string; blurb: string }[] = [
  { id: "veg", label: "Vegetarian", blurb: "No meat, fish or egg" },
  { id: "jain", label: "Jain", blurb: "Veg, no roots or onion-garlic" },
  { id: "eggetarian", label: "Eggetarian", blurb: "Veg plus eggs" },
  { id: "nonveg", label: "Non-veg", blurb: "Anything goes" },
];

export const ALLERGENS = ["dairy", "egg", "gluten", "peanut", "shellfish", "soy", "tree_nut"] as const;

export const CITIES = ["Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Pune", "Chennai"] as const;

export const FINAL_STATUSES: OrderStatus[] = ["DELIVERED", "CANCELLED"];

export interface Suggestions {
  daypart: string;
  time: string;
  weather: { temp_c: number; sky: string } | null;
  chips: { label: string; ask: string }[];
}

export interface Memories {
  memories: { id: string; text: string }[];
  favourites: string[];
}

export interface GroupDish {
  id: string;
  name: string;
  price: number;
  veg_type: "veg" | "egg" | "nonveg";
  restaurant: string;
}

export interface GroupView {
  code: string;
  host_name: string;
  city: string;
  restaurant: { id: string; name: string } | null;
  closed: boolean;
  items: { id: string; guest_name: string; dish_id: string; dish_name: string; veg_type: string; quantity: number; line_total: number }[];
  total: number;
}
