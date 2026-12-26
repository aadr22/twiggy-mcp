import type { ToolSet } from "ai";

type McpResult = { isError?: boolean; structuredContent?: unknown };

/** Repeated or unused: dishes are nested under their restaurant, and eta_minutes already includes the prep time. */
const DROP_FROM_DISH = ["restaurant_id", "prep_minutes"];

/**
 * A tool result as the model reads it. It is sent again with every later request in the chat, and input is
 * most of what Genie costs, so empty fields and repeated ids are left out. Every dish keeps safe_for_you,
 * its allergens and any reason it is blocked.
 */
export function compact(value: unknown): unknown {
  if (Array.isArray(value)) return value.map(compact);
  if (typeof value !== "object" || value === null) return value;
  const isDish = "safe_for_you" in value;
  return Object.fromEntries(Object.entries(value)
    .filter(([key, v]) => v !== null && !(isDish && (DROP_FROM_DISH.includes(key) || (key === "blocked_reasons" && Array.isArray(v) && v.length === 0))))
    .map(([key, v]) => [key, compact(v)]));
}

/** The same tools, with short results for the model. The page and the code rules still see the full result. */
export function withCompactOutput(tools: ToolSet): ToolSet {
  return Object.fromEntries(Object.entries(tools).map(([name, tool]) => {
    const original = tool.toModelOutput?.bind(tool);
    const toModelOutput = (options: Parameters<NonNullable<typeof original>>[0]) => {
      const { isError, structuredContent } = (options.output ?? {}) as McpResult;
      if (structuredContent && !isError) return { type: "text" as const, value: JSON.stringify(compact(structuredContent)) };
      return original ? original(options) : { type: "json" as const, value: options.output as never };
    };
    return [name, { ...tool, toModelOutput } as typeof tool];
  }));
}
