import { describe, expect, it } from "vitest";
import { cartEvent, gatedTools } from "../agent";
import { needsSecondYes } from "../turns";

describe("orders that need a second yes", () => {
  it("covers both above ₹2,000 and above the user's budget", () => {
    expect(needsSecondYes({ structuredContent: { requires_high_value_confirmation: true } })).toBe(true);
    expect(needsSecondYes({ structuredContent: { requires_high_value_confirmation: false, requires_over_budget_confirmation: true } })).toBe(true);
    expect(needsSecondYes({ structuredContent: { requires_high_value_confirmation: false, requires_over_budget_confirmation: false } })).toBe(false);
    expect(needsSecondYes(undefined)).toBe(false);
  });
});

it("treats a change of group as a cart change, so the old preview no longer counts", () => {
  expect(cartEvent([{ name: "preview_order", ok: true }, { name: "set_group", ok: true }])).toBe("changed");
  expect(JSON.stringify(gatedTools("yes", true))).toContain("set_group");
});
