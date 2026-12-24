/** Current weather for the six Twiggy cities, from Open-Meteo (no key; only the city centre is sent). */
const CITIES: Record<string, [lat: number, lng: number]> = {
  bengaluru: [12.97, 77.59], mumbai: [19.08, 72.88], delhi: [28.61, 77.21],
  hyderabad: [17.39, 78.49], pune: [18.52, 73.86], chennai: [13.08, 80.27],
};
const CACHE_MS = 15 * 60 * 1000;
const TIMEOUT_MS = 1200;
const RAIN_CODE = 51; // WMO codes from 51 up are drizzle, rain, snow and storms
const HOT_C = 32;
const COOL_C = 18;

export type Weather = { tempC: number; kind: "rain" | "hot" | "cool" | "mild" };

const cache = new Map<string, { at: number; weather: Weather }>();

export function readWeather(body: unknown): Weather | null {
  const now = (body as { current?: { temperature_2m?: unknown; weather_code?: unknown } } | null)?.current;
  if (typeof now?.temperature_2m !== "number" || typeof now.weather_code !== "number") return null;
  const tempC = Math.round(now.temperature_2m);
  const kind = now.weather_code >= RAIN_CODE ? "rain" : tempC >= HOT_C ? "hot" : tempC <= COOL_C ? "cool" : "mild";
  return { tempC, kind };
}

/** Null when the city is unknown or the service is slow or down: weather is a nicety, never a blocker. */
export async function currentWeather(city: string): Promise<Weather | null> {
  const key = city.trim().toLowerCase();
  const place = CITIES[key];
  if (!place) return null;
  const hit = cache.get(key);
  if (hit && Date.now() - hit.at < CACHE_MS) return hit.weather;
  try {
    const url = `https://api.open-meteo.com/v1/forecast?latitude=${place[0]}&longitude=${place[1]}&current=temperature_2m,weather_code`;
    const res = await fetch(url, { signal: AbortSignal.timeout(TIMEOUT_MS), cache: "no-store" });
    const weather = res.ok ? readWeather(await res.json()) : null;
    if (weather) cache.set(key, { at: Date.now(), weather });
    return weather;
  } catch {
    return null;
  }
}

export function weatherLine(city: string, w: Weather | null): string {
  return w ? ` Weather in ${city} now: ${w.tempC}°C${w.kind === "rain" ? " and raining" : ""}.` : "";
}
