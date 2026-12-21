import { describe, expect, it } from "vitest";
import { gatedTools, isExplicitYes, systemPrompt } from "../agent";

describe("isExplicitYes", () => {
  it.each(["yes", "Yes!", "yes please", "ok", "confirm", "go ahead", "haan", "theek hai", "place the order"])(
    "accepts %s", (t) => expect(isExplicitYes(t)).toBe(true));
  it.each(["no", "yes but not now", "wait", "make it two", "is it spicy?", "ok don't order yet", "something nice"])(
    "rejects %s", (t) => expect(isExplicitYes(t)).toBe(false));
});

describe("gatedTools", () => {
  it("hides place_order unless the user just said yes", () => {
    expect(gatedTools("chicken biryani for two")).toContain("place_order");
    expect(gatedTools("yes")).not.toContain("place_order");
  });
  it("hides cancel_order unless the user asks to cancel", () => {
    expect(gatedTools("hi")).toContain("cancel_order");
    expect(gatedTools("cancel my order")).not.toContain("cancel_order");
  });
});

describe("systemPrompt", () => {
  it("includes the profile constraints", () => {
    const p = systemPrompt({ id: "1", email: "a", name: "A", diet: "jain", allergens: ["gluten"], city: "Pune", address: "X", budget: 400 });
    expect(p).toContain("diet jain");
    expect(p).toContain("gluten");
    expect(p).toContain("₹400");
  });
});

import { highValueConfirmed } from "../agent";

describe("highValueConfirmed", () => {
  const preview = { role: "assistant" as const, text: "₹2400, shall I?", highValuePreview: true };
  it("needs two yeses after a high-value preview", () => {
    expect(highValueConfirmed([preview, { role: "user", text: "yes" }])).toBe(false);
    expect(highValueConfirmed([preview, { role: "user", text: "yes" },
      { role: "assistant", text: "That is ₹2400, confirm again?" }, { role: "user", text: "yes confirm" }])).toBe(true);
  });
  it("is false with no high-value preview", () => {
    expect(highValueConfirmed([{ role: "user", text: "yes" }, { role: "user", text: "yes" }])).toBe(false);
  });
});
