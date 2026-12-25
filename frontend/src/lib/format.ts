export const rupees = (n: number): string => `₹${Math.round(n).toLocaleString("en-IN")}`;

export const prettyAllergen = (a: string): string => a.replace("_", " ");

export function greeting(now = new Date()): string {
  const h = now.getHours();
  if (h < 5) return "Up late";
  if (h < 12) return "Good morning";
  if (h < 17) return "Good afternoon";
  if (h < 21) return "Good evening";
  return "Good night";
}

/** A small seasonal label for the header. */
export function seasonLabel(now = new Date()): string {
  const m = now.getMonth();
  const d = now.getDate();
  if (m === 11 && d === 24) return "Christmas Eve";
  if (m === 11 && d === 25) return "Merry Christmas";
  if ((m === 11 && d > 25) || (m === 0 && d <= 2)) return "Happy holidays";
  if (m === 11 || m === 0 || m === 1) return "Winter nights";
  return "Cosy evenings";
}

/** Suggestions that follow the time of day, so the first screen always feels relevant. */
export function suggestions(now = new Date()): { label: string; prompt: string }[] {
  const h = now.getHours();
  const timed =
    h >= 5 && h < 11
      ? { label: "A warm breakfast", prompt: "Something warm and light for breakfast under ₹200" }
      : h >= 11 && h < 16
        ? { label: "Lunch under ₹300", prompt: "Lunch for one under ₹300, something filling" }
        : h >= 16 && h < 19
          ? { label: "Evening snacks", prompt: "Hot evening snacks with chai, under ₹250" }
          : h >= 19 && h < 23
            ? { label: "Dinner for two", prompt: "A cosy dinner for two, keep it under my budget" }
            : { label: "Late-night comfort", prompt: "Late-night comfort food, quick delivery please" };
  return [
    timed,
    { label: "Veg biryani under ₹300", prompt: "veg biryani under 300" },
    { label: "Surprise me, warm and spicy", prompt: "Surprise me with something warm and spicy within my budget" },
    { label: "Kuch garma-garam", prompt: "Kuch garma-garam khilao, budget mein" },
  ];
}
