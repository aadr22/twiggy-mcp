// Spaces are collapsed first and every repeat has a maximum, so a long message can't make these slow.
const MAX_TEXT = 2000;
const AMOUNT = "(?:₹|rs\\.?|inr)? ?(\\d[\\d,]{0,8})(?![\\d,])";
const LIMITS = [
  new RegExp(`(?:under|below|within|less than|max(?:imum)?|up ?to|at most|budget(?: is| of)?) ?${AMOUNT}(?! ?(?:min|km))`, "gi"),
  new RegExp(`${AMOUNT} ?(?:rs|rupees|rupaye|rupay|रुपये|रुपए)? ?(?:ke andar|ke under|se kam|tak|के अंदर|से कम|तक)`, "gi"),
];

/** The most recent price limit the user typed for the order ("under 300", "300 ke andar"), or null. */
export function statedLimit(userTexts: string[]): number | null {
  for (const raw of [...userTexts].reverse()) {
    const text = raw.slice(0, MAX_TEXT).replace(/\s+/g, " ");
    if (/\b(each|per (person|dish|plate|head))\b/i.test(text)) continue;
    const found = LIMITS.flatMap((re) => [...text.matchAll(re)])
      .map((m) => Number(m[1].replaceAll(",", ""))).filter((n) => n >= 20);
    if (found.length) return found[found.length - 1];
  }
  return null;
}
