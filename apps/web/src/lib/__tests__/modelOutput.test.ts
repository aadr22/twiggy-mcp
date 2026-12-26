import { convertToModelMessages, jsonSchema, tool, type ToolSet, type UIMessage } from "ai";
import { describe, expect, it } from "vitest";
import { systemPrompt } from "../agent";
import { compact, withCompactOutput } from "../modelOutput";

const dish = { id: "D1", restaurant_id: "R1", name: "Dosa", allergens: ["dairy"], price: 90, prep_minutes: 9, eta_minutes: 30, safe_for_you: true, blocked_reasons: [] as string[] };
const result = { structuredContent: { results: [{ id: "R1", matching_dishes: [dish] }], applied_filters: { query: null } } };
const tools = withCompactOutput({ search: tool({ inputSchema: jsonSchema({ type: "object" }) }) } as ToolSet);

describe("what the model is sent", () => {
  it("leaves out empty and repeated fields but nothing about safety", () => {
    expect(compact(result.structuredContent)).toEqual({
      results: [{ id: "R1", matching_dishes: [{ id: "D1", name: "Dosa", allergens: ["dairy"], price: 90, eta_minutes: 30, safe_for_you: true }] }],
      applied_filters: {},
    });
    const reasons = ["contains your allergen(s): dairy"];
    expect(compact({ ...dish, safe_for_you: false, blocked_reasons: reasons })).toMatchObject({ safe_for_you: false, blocked_reasons: reasons });
  });
  it("sends an earlier result once, not as text and again as data", async () => {
    const output = { ...result, content: [{ type: "text", text: JSON.stringify(result.structuredContent) }] };
    const messages = [{ id: "1", role: "assistant", parts: [{ type: "dynamic-tool", toolName: "search", toolCallId: "t", state: "output-available", input: {}, output }] }] as UIMessage[];
    const sent = JSON.stringify(await convertToModelMessages(messages, { tools }));
    expect(sent.match(/Dosa/g)).toHaveLength(1);
  });
  it("keeps the changing time at the end of the instructions, so Gemini can reuse the rest", () => {
    const p = { id: "1", email: "a", name: "A", diet: "veg" as const, allergens: [], city: "Pune", address: "X", budget: 400 };
    const [a, b] = [3, 4].map((h) => systemPrompt(p, { now: new Date(Date.UTC(2026, 11, 26, h)) }).split("Time in India")[0]);
    expect(a).toBe(b);
    expect(a.length).toBeGreaterThan(4000);
  });
});
