import { expect, test } from "vitest";
import { chunks, isHindi, speakable } from "../speech";

test("reads prices as rupees and drops markdown", () => {
  expect(speakable("**Total:** ₹1,272\n- 2 × [Paneer Tikka](https://x.y)")).toBe("Total: 1272 rupees. 2 × Paneer Tikka.");
});

test("uses Hindi words and a Hindi voice for a Hindi reply", () => {
  expect(speakable("कुल ₹272 है।")).toBe("कुल 272 रुपये है।");
  expect(isHindi("ऑर्डर कर दूँ?")).toBe(true);
  expect(isHindi("Kya main order kar doon?")).toBe(false);
});

test("leaves out emoji and bare links", () => {
  expect(speakable("Enjoy! 🍛 https://twiggy.dev")).toBe("Enjoy!");
});

test("splits a long reply into short pieces without losing any of it", () => {
  const text = Array.from({ length: 12 }, (_, i) => `Sentence number ${i} is here.`).join(" ");
  const parts = chunks(text, 60);
  expect(parts.length).toBeGreaterThan(1);
  expect(parts.every((p) => p.length <= 60)).toBe(true);
  expect(parts.join(" ")).toBe(text);
});
