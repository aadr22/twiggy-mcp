import { createGoogleGenerativeAI } from "@ai-sdk/google";
import { createMCPClient } from "@ai-sdk/mcp";
import { isStepCount } from "ai";
import { gatedTools, secondYesGiven, previewWaiting, shownConfirmation, stepRules, systemPrompt, type TurnSummary } from "./agent";
import type { Profile } from "./backend";
import { replyLanguage } from "./language";
import { statedLimit } from "./limit";
import { withCompactOutput } from "./modelOutput";
import { findUsual, usualPromptLine, type PastOrder } from "./usual";
import { currentWeather, weatherLine } from "./weather";
import { isExplicitYes } from "./yes";

export const MAX_STEPS = 10;
export const MODEL_ID = process.env.GENIE_MODEL ?? "gemini-flash-lite-latest";

/** Everything one Genie turn needs: model, system prompt and the gated MCP tool set. Shared by the
 * chat route and the eval runner so evals exercise exactly what users get. */
export async function genieTurn(apiUrl: string, token: string, profile: Profile, turns: TurnSummary[], visitor: Record<string, string> = {}) {
  const userTexts = turns.filter((t) => t.role === "user").map((t) => t.text);
  const lastUserText = userTexts.at(-1) ?? "";
  const waiting = previewWaiting(turns);
  const google = createGoogleGenerativeAI({ apiKey: process.env.GEMINI_API_KEY });
  const mcp = await createMCPClient({
    transport: { type: "http", url: `${apiUrl}/mcp`, headers: { ...visitor, Authorization: `Bearer ${token}` } },
  });
  const [tools, past, weather] = await Promise.all([mcp.tools(), pastOrders(apiUrl, token, visitor), currentWeather(profile.city)]);
  for (const name of gatedTools(lastUserText, waiting)) delete tools[name];
  const place = tools.place_order;
  if (place?.execute) {
    const execute = place.execute.bind(place);
    // Code-level rule: the confirm_* flags only count after two separate explicit yeses.
    const shown = shownConfirmation(turns);
    place.execute = (async (input: unknown, options: Parameters<typeof execute>[1]) => {
      const given = input as { confirmation_id: string; confirm_high_value?: boolean; confirm_over_budget?: boolean };
      // Always the preview the user said yes to: models miscopy long ids, and must not swap in a preview
      // made during this turn that nobody has seen.
      const args = shown ? { ...given, confirmation_id: shown } : given;
      // Before the second yes, strip the flags: the server then refuses once with the amount (and
      // records that it asked), which is exactly what the model should relay to the user.
      const safe = secondYesGiven(turns) ? args : { ...args, confirm_high_value: false, confirm_over_budget: false };
      return execute(safe, options);
    }) as typeof place.execute;
  }
  return {
    model: google(MODEL_ID),
    system: systemPrompt(profile, {
      memory: usualPromptLine(findUsual(past)), limit: statedLimit(userTexts), language: replyLanguage(userTexts),
      weather: weatherLine(profile.city, weather),
    }),
    tools: withCompactOutput(tools),
    stopWhen: isStepCount(MAX_STEPS),
    prepareStep: stepRules(MAX_STEPS, waiting && isExplicitYes(lastUserText)),
    close: () => mcp.close(),
  };
}

async function pastOrders(apiUrl: string, token: string, visitor: Record<string, string>): Promise<PastOrder[]> {
  try {
    const res = await fetch(`${apiUrl}/api/orders`, { headers: { ...visitor, authorization: `Bearer ${token}` }, cache: "no-store" });
    return res.ok ? ((await res.json()) as PastOrder[]) : [];
  } catch {
    return []; // memory is a nicety; never block a turn on it
  }
}
