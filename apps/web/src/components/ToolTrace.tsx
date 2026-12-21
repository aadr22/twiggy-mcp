"use client";

import type { DynamicToolUIPart } from "ai";

const LABELS: Record<string, string> = {
  search_restaurants: "Searching restaurants",
  get_menu: "Reading menu",
  add_to_cart: "Adding to cart",
  update_cart_item: "Updating cart",
  view_cart: "Checking cart",
  preview_order: "Preparing order preview",
  place_order: "Placing order",
  track_order: "Tracking order",
  cancel_order: "Cancelling order",
  get_order_history: "Looking up past orders",
};

/** A readable, collapsible trace of one MCP tool call. */
export default function ToolTrace({ part }: { part: DynamicToolUIPart }) {
  const done = part.state === "output-available";
  const failed = part.state === "output-error";
  const icon = failed ? "⚠️" : done ? "✓" : "…";
  let errorText = failed ? part.errorText : "";
  try {
    const parsed = JSON.parse(errorText.replace(/^[^{]*/, ""));
    errorText = parsed.message ?? errorText;
  } catch { /* keep raw text */ }
  return (
    <details className={`rounded-lg border text-xs ${failed ? "border-amber-400 bg-amber-50 dark:bg-amber-950" : "border-zinc-200 bg-zinc-50 dark:border-zinc-800 dark:bg-zinc-900"}`}>
      <summary className="cursor-pointer px-3 py-1.5 font-mono">
        {icon} {LABELS[part.toolName] ?? part.toolName}
        {failed && <span className="ml-2 font-sans text-amber-700 dark:text-amber-300">{errorText}</span>}
      </summary>
      <div className="space-y-1 px-3 pb-2">
        <pre className="overflow-x-auto whitespace-pre-wrap">in: {JSON.stringify(part.input)}</pre>
        {done && <pre className="max-h-48 overflow-auto whitespace-pre-wrap">out: {JSON.stringify(part.output, null, 1).slice(0, 2000)}</pre>}
      </div>
    </details>
  );
}
