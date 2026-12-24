import type { UIMessage } from "ai";
import { cartEvent, type TurnSummary } from "./agent";
import { toolFailure } from "./toolParts";

type ToolPartLike = { type: string; toolName?: string; state?: string; output?: unknown };

/** Reduce UI messages to the per-turn facts the code-level rules need. */
export function summarizeUIMessages(messages: UIMessage[]): TurnSummary[] {
  return messages.map((m) => {
    const parts = m.parts as ToolPartLike[];
    const text = parts.map((p) => (p.type === "text" ? (p as unknown as { text: string }).text : "")).join(" ").trim();
    const secondYesPreview = parts.some((p) => p.type === "dynamic-tool" && p.toolName === "preview_order" &&
      p.state === "output-available" && needsSecondYes(p.output));
    const calls = parts.filter((p) => p.type === "dynamic-tool" && p.state?.startsWith("output-"))
      .map((p) => ({ name: p.toolName ?? "", ok: toolFailure(p) === null }));
    const confirmationId = parts.filter((p) => p.type === "dynamic-tool" && p.toolName === "preview_order")
      .map((p) => confirmationOf(p.output)).findLast(Boolean);
    return { role: m.role === "user" ? "user" : "assistant", text, secondYesPreview, cartEvent: cartEvent(calls), confirmationId };
  });
}

/** Above ₹2,000 or above the user's budget: the user must say yes twice. */
export function needsSecondYes(output: unknown): boolean {
  type Flags = { requires_high_value_confirmation?: boolean; requires_over_budget_confirmation?: boolean };
  const o = output as (Flags & { structuredContent?: Flags }) | undefined;
  const flags = o?.structuredContent ?? o;
  return Boolean(flags?.requires_high_value_confirmation || flags?.requires_over_budget_confirmation);
}

export function confirmationOf(output: unknown): string | undefined {
  const o = output as { structuredContent?: { confirmation_id?: string }; confirmation_id?: string } | undefined;
  return o?.structuredContent?.confirmation_id ?? o?.confirmation_id;
}
