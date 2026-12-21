import type { UIMessage } from "ai";
import type { TurnSummary } from "./agent";

type ToolPartLike = { type: string; toolName?: string; state?: string; output?: unknown };

/** Reduce UI messages to the per-turn facts the code-level rules need. */
export function summarizeUIMessages(messages: UIMessage[]): TurnSummary[] {
  return messages.map((m) => {
    const parts = m.parts as ToolPartLike[];
    const text = parts.map((p) => (p.type === "text" ? (p as unknown as { text: string }).text : "")).join(" ").trim();
    const highValuePreview = parts.some((p) => p.type === "dynamic-tool" && p.toolName === "preview_order" &&
      p.state === "output-available" && isHighValue(p.output));
    return { role: m.role === "user" ? "user" : "assistant", text, highValuePreview };
  });
}

export function isHighValue(output: unknown): boolean {
  const o = output as { structuredContent?: { requires_high_value_confirmation?: boolean }; requires_high_value_confirmation?: boolean };
  return Boolean(o?.structuredContent?.requires_high_value_confirmation ?? o?.requires_high_value_confirmation);
}
