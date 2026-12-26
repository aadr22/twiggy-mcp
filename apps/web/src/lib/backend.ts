import { cookies, headers as requestHeaders } from "next/headers";

export const API_URL = (process.env.TWIGGY_API_URL ?? "http://127.0.0.1:8765").replace(/\/$/, "");
export const TOKEN_COOKIE = "twiggy_token";

export async function getToken(): Promise<string | undefined> {
  return (await cookies()).get(TOKEN_COOKIE)?.value;
}

const TIMEOUT_MS = 25_000;

/**
 * Tells the API which visitor a call is for, so its limits count people rather than this website's address.
 * The API believes it only with the shared secret. Vercel sets x-real-ip itself; a visitor can't choose it.
 */
export async function visitorHeaders(): Promise<Record<string, string>> {
  const secret = process.env.WEB_PROXY_SECRET;
  const visitor = secret && (await requestHeaders()).get("x-real-ip");
  return visitor ? { "x-twiggy-visitor": visitor, "x-twiggy-proxy-secret": secret } : {};
}

/** Gives up after 25 seconds unless the caller passes its own signal (live tracking stays open for longer). */
export async function backend(path: string, init: RequestInit = {}, token?: string): Promise<Response> {
  const headers = new Headers(init.headers);
  headers.set("content-type", "application/json");
  if (token) headers.set("authorization", `Bearer ${token}`);
  for (const [name, value] of Object.entries(await visitorHeaders())) headers.set(name, value);
  return fetch(`${API_URL}${path}`, { signal: AbortSignal.timeout(TIMEOUT_MS), ...init, headers, cache: "no-store" });
}

export type Profile = {
  id: string;
  email: string;
  name: string;
  diet: "veg" | "jain" | "eggetarian" | "nonveg";
  allergens: string[];
  city: string;
  address: string;
  budget: number;
};
