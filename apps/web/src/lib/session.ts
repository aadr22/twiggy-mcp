export type SessionState = "signed-out" | "ready" | "waking";

/**
 * What the first page should show, from the answer to "who am I?" (null: no answer at all).
 * Only a real 401 means signed out. The API's free host sleeps and answers 502 while it wakes, and showing
 * the login form then would look as if the account were gone.
 */
export function sessionState(hasToken: boolean, status: number | null): SessionState {
  if (!hasToken || status === 401) return "signed-out";
  return status === 200 ? "ready" : "waking";
}
