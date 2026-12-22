import { createGoogleGenerativeAI } from "@ai-sdk/google";
import { createMCPClient } from "@ai-sdk/mcp";
import { isStepCount } from "ai";
import { gatedTools, highValueConfirmed, systemPrompt, type TurnSummary } from "./agent";
import type { Profile } from "./backend";
import { findUsual, usualPromptLine, type PastOrder } from "./usual";

export const MAX_STEPS = 8;
export const MODEL_ID = process.env.GENIE_MODEL ?? "gemini-flash-lite-latest";

/** Everything one Genie turn needs: model, system prompt and the gated MCP tool set. Shared by the
 * chat route and the eval runner so evals exercise exactly what users get. */
export async function genieTurn(apiUrl: string, token: string, profile: Profile, turns: TurnSummary[]) {
  const lastUserText = [...turns].reverse().find((t) => t.role === "user")?.text ?? "";
  const google = createGoogleGenerativeAI({ apiKey: process.env.GEMINI_API_KEY });
  const mcp = await createMCPClient({
    transport: { type: "http", url: `${apiUrl}/mcp`, headers: { Authorization: `Bearer ${token}` } },
  });
  const [tools, past] = await Promise.all([mcp.tools(), pastOrders(apiUrl, token)]);
  for (const name of gatedTools(lastUserText)) delete tools[name];
  const place = tools.place_order;
  if (place?.execute) {
    const execute = place.execute.bind(place);
    // Code-level rule: confirm_high_value only counts after two separate explicit yeses.
    type Result = Awaited<ReturnType<typeof execute>>;
    place.execute = (async (input: unknown, options: Parameters<typeof execute>[1]) => {
      const args = input as { confirm_high_value?: boolean };
      if (args.confirm_high_value && !highValueConfirmed(turns)) {
        const message = JSON.stringify({ error: "high_value_reconfirmation_required",
          message: "Total is above ₹2000. Tell the user the exact amount and ask them to confirm it again." });
        return { isError: true, content: [{ type: "text", text: message }] } as unknown as Result;
      }
      return execute(input, options);
    }) as typeof place.execute;
  }
  return {
    model: google(MODEL_ID),
    system: systemPrompt(profile, new Date(), usualPromptLine(findUsual(past))),
    tools,
    stopWhen: isStepCount(MAX_STEPS),
    close: () => mcp.close(),
  };
}

async function pastOrders(apiUrl: string, token: string): Promise<PastOrder[]> {
  try {
    const res = await fetch(`${apiUrl}/api/orders`, { headers: { authorization: `Bearer ${token}` }, cache: "no-store" });
    return res.ok ? ((await res.json()) as PastOrder[]) : [];
  } catch {
    return []; // memory is a nicety; never block a turn on it
  }
}
