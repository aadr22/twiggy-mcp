const MARK: Record<string, [label: string, tone: string]> = {
  veg: ["Vegetarian", "border-[#15803d] text-[#15803d] dark:border-[#4ade80] dark:text-[#4ade80]"],
  egg: ["Contains egg", "border-[#a16207] text-[#a16207] dark:border-[#facc15] dark:text-[#facc15]"],
  nonveg: ["Non-vegetarian", "border-[#b91c1c] text-[#b91c1c] dark:border-[#f87171] dark:text-[#f87171]"],
};

/** The square-and-dot mark used on Indian food packaging. */
export default function FoodMark({ type }: { type: string }) {
  const [label, tone] = MARK[type] ?? MARK.nonveg;
  return (
    <span role="img" aria-label={label} title={label} className={`mt-1 grid size-3.5 shrink-0 place-items-center rounded-[2px] border-[1.5px] ${tone}`}>
      <span className="size-1.5 rounded-full bg-current" />
    </span>
  );
}
