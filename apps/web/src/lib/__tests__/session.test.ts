import { expect, test } from "vitest";
import { sessionState } from "../session";

test("no token or a rejected token shows the login form", () => {
  expect(sessionState(false, null)).toBe("signed-out");
  expect(sessionState(true, 401)).toBe("signed-out");
});

test("a signed-in user is not logged out while the API wakes up", () => {
  expect(sessionState(true, 502)).toBe("waking");
  expect(sessionState(true, null)).toBe("waking");
});

test("a known user goes straight to the chat", () => {
  expect(sessionState(true, 200)).toBe("ready");
});
