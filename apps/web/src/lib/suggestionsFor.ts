import { backend, type Profile } from "./backend";
import { hourInIndia, pickSuggestions, type FoundDish, type Suggestion } from "./suggestions";
import { currentWeather, type Weather } from "./weather";

type Found = { results: { matching_dishes: FoundDish[] }[] };

async function getJson<T>(path: string, token: string): Promise<T | null> {
  const res = await backend(path, {}, token).catch(() => null);
  return res?.ok ? ((await res.json()) as T) : null;
}

/** Loaded on the server before the page is drawn, so the cards never move under a click. */
export async function suggestionsFor(profile: Profile, token: string): Promise<{ cards: Suggestion[]; weather: Weather | null }> {
  const [found, orders, weather] = await Promise.all([
    getJson<Found>("/api/restaurants?limit=20", token),
    getJson<unknown[]>("/api/orders", token),
    currentWeather(profile.city),
  ]);
  const dishes = found?.results.flatMap((r) => r.matching_dishes) ?? [];
  return { cards: pickSuggestions(dishes, hourInIndia(new Date()), weather, (orders?.length ?? 0) > 0), weather };
}
