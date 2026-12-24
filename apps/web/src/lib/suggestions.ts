import type { Weather } from "./weather";

export type Suggestion = { why: string; say: string };
export type FoundDish = { name: string };

const MEALS = [
  { from: 5, why: "For breakfast", dishes: ["Masala Dosa", "Idli Sambar", "Aloo Paratha", "Medu Vada", "Rava Upma"] },
  { from: 11, why: "For lunch", dishes: ["Veg Thali", "Chole Bhature", "Hyderabadi Chicken Biryani", "Veg Dum Biryani", "Paneer Butter Masala", "Millet Khichdi", "Lemon Rice", "Jeera Rice"] },
  { from: 16, why: "For an evening snack", dishes: ["Pani Puri", "Chicken Kathi Roll", "Bhel Puri", "Pav Bhaji", "Vada Pav", "Dabeli", "Sprouts Chaat", "Medu Vada"] },
  { from: 19, why: "For dinner", dishes: ["Butter Chicken", "Kadai Paneer", "Mutton Biryani", "Paneer Biryani", "Dal Makhani", "Schezwan Fried Rice", "Paneer Butter Masala", "Millet Khichdi", "Masala Dosa", "Jeera Rice"] },
  { from: 23, why: "For a late bite", dishes: ["Veg Hakka Noodles", "Egg Fried Rice", "Chicken Kathi Roll", "Pav Bhaji", "Millet Khichdi", "Idli Sambar", "Jeera Rice"] },
];
const WEATHER: Record<Weather["kind"], { why: string; dishes: string[] } | null> = {
  rain: { why: "It's raining", dishes: ["Vada Pav", "Pav Bhaji", "Medu Vada", "Veg Manchurian", "Fish Fry", "Millet Khichdi"] },
  hot: { why: "It's hot out", dishes: ["Fruit Custard", "Bhel Puri", "Quinoa Salad", "Sprouts Chaat", "Lemon Rice"] },
  cool: { why: "It's cool out", dishes: ["Dal Makhani", "Rogan Josh", "Veg Manchurian", "Millet Khichdi", "Idli Sambar"] },
  mild: null,
};
const SWEETS = ["Gulab Jamun", "Rasmalai", "Fruit Custard", "Chocolate Brownie", "Peanut Chikki"];
export const GROUP_CARD: Suggestion = { why: "Eating together", say: "Order for a group" };
export const USUAL_CARD: Suggestion = { why: "You've had it before", say: "Order my usual" };
const FALLBACK: Suggestion[] = [
  { why: "Quick and hot", say: "Something spicy under ₹300" },
  { why: "Easy choice", say: "Get me a light meal" },
  { why: "For two", say: "Dinner for two under ₹600" },
];

/** India has one time zone, so the hour is the same in every Twiggy city. */
export const hourInIndia = (now: Date) => Number(now.toLocaleString("en-GB", { timeZone: "Asia/Kolkata", hour: "2-digit", hour12: false })) % 24;

const meal = (hour: number) => MEALS.findLast((m) => hour >= m.from) ?? MEALS[MEALS.length - 1];
const baseName = (name: string) => name.replace(/ \(.*\)$/, "");

/**
 * Up to four starting ideas that fit the hour, the weather and the user. `found` holds dishes the API
 * already filtered for this user's city, diet and allergies, so a card never offers something unsafe.
 */
export function pickSuggestions(found: FoundDish[], hour: number, weather: Weather | null, hasOrders: boolean): Suggestion[] {
  // Names only: search shortens long dish lists, so the lowest price here may not be the real one.
  const safe = new Set(found.map((d) => baseName(d.name)));
  const used = new Set<string>();
  const card = (why: string, names: string[]): Suggestion[] => {
    const name = names.find((n) => safe.has(n) && !used.has(n));
    if (!name) return [];
    used.add(name);
    return [{ why, say: name }];
  };
  const now = meal(hour);
  const outside = weather && WEATHER[weather.kind];
  const ideas = [
    ...(outside ? card(`${outside.why}, ${weather.tempC}°C`, outside.dishes) : []),
    ...card(now.why, now.dishes),
    ...(outside ? [] : card("Another idea", now.dishes)),
    ...(hasOrders ? [USUAL_CARD] : card("Something sweet", SWEETS)),
  ];
  return [...ideas, ...FALLBACK].slice(0, 3).concat(GROUP_CARD);
}
