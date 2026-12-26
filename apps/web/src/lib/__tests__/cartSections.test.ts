import { describe, expect, it } from "vitest";
import { cartSections, personLabel } from "../cartSections";

describe("cartSections", () => {
  it("puts shared dishes first and gives each person their own section", () => {
    const items = [{ id: 1, for_person: "Sam" }, { id: 2, for_person: null }, { id: 3, for_person: "me" }, { id: 4 }, { id: 5, for_person: "Sam" }];
    expect(cartSections(items).map((s) => [s.title, s.lines.map((l) => l.id)])).toEqual([
      ["Shared by everyone", [2, 4]], ["Just for Sam", [1, 5]], ["Just for you", [3]],
    ]);
  });
  it("shows the signed-in user as You", () => {
    expect([personLabel("me"), personLabel("Riya")]).toEqual(["You", "Riya"]);
  });
});
