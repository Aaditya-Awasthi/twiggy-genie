/** The Indian food-labelling mark: green = veg, brown/amber = egg, red = non-veg. */
export function VegDot({ type }: { type: string }) {
  const color = type === "veg" ? "#25a56b" : type === "egg" ? "#e8a82a" : "#ee4455";
  const label = type === "veg" ? "Vegetarian" : type === "egg" ? "Contains egg" : "Non-vegetarian";
  return (
    <span
      role="img"
      aria-label={label}
      title={label}
      className="inline-flex h-4 w-4 shrink-0 items-center justify-center rounded-[4px] border-2 bg-white"
      style={{ borderColor: color }}
    >
      {type === "nonveg" ? (
        <svg width="8" height="8" viewBox="0 0 8 8" aria-hidden="true">
          <polygon points="4,0.5 7.5,7 0.5,7" fill={color} />
        </svg>
      ) : (
        <span className="h-2 w-2 rounded-full" style={{ background: color }} />
      )}
    </span>
  );
}
