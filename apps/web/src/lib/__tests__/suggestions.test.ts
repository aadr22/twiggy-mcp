import { describe, expect, it } from "vitest";
import { GROUP_CARD, hourInIndia, pickSuggestions, USUAL_CARD } from "../suggestions";

const dish = (name: string) => ({ name });
const MENU = [dish("Masala Dosa (Spicy)"), dish("Masala Dosa"), dish("Vada Pav"), dish("Pav Bhaji"),
  dish("Butter Chicken"), dish("Dal Makhani"), dish("Gulab Jamun"), dish("Veg Thali"), dish("Bhel Puri")];

describe("pickSuggestions", () => {
  it("changes with the time of day", () => {
    expect(pickSuggestions(MENU, 8, null, false)[0]).toEqual({ why: "For breakfast", say: "Masala Dosa" });
    expect(pickSuggestions(MENU, 13, null, false)[0].say).toContain("Veg Thali");
    expect(pickSuggestions(MENU, 20, null, false)[0].say).toContain("Butter Chicken");
    expect(pickSuggestions(MENU, 2, null, false)[0].why).toBe("For a late bite");
  });
  it("puts a dish that suits the weather first", () => {
    const [first] = pickSuggestions(MENU, 20, { tempC: 24, kind: "rain" }, false);
    expect(first).toEqual({ why: "It's raining, 24°C", say: "Vada Pav" });
  });
  it("only names dishes the server said are safe for this user", () => {
    const say = pickSuggestions([dish("Dal Makhani")], 20, { tempC: 24, kind: "rain" }, false).map((c) => c.say).join();
    expect(say).toContain("Dal Makhani");
    expect(say).not.toMatch(/Butter Chicken|Vada Pav/);
  });
  it("offers the usual once there is a past order", () => {
    expect(pickSuggestions(MENU, 13, null, true)).toContainEqual(USUAL_CARD);
    expect(pickSuggestions(MENU, 13, null, false)).not.toContainEqual(USUAL_CARD);
  });
  it("always gives four different cards, even when the search failed", () => {
    for (const found of [[], MENU]) for (let hour = 0; hour < 24; hour++) {
      const cards = pickSuggestions(found, hour, null, false);
      expect(new Set(cards.map((c) => c.say)).size).toBe(4);
      expect(cards.at(-1)).toEqual(GROUP_CARD);
    }
  });
});

it("reads the hour in India whatever the server's time zone", () => {
  expect(hourInIndia(new Date("2026-12-24T18:45:00Z"))).toBe(0);
  expect(hourInIndia(new Date("2026-12-24T07:00:00Z"))).toBe(12);
});
