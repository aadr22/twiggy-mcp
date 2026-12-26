import { convertToModelMessages, createUIMessageStreamResponse, streamText, toUIMessageStream } from "ai";
import { API_URL, backend, getToken, visitorHeaders, type Profile } from "@/lib/backend";
import { readChat } from "@/lib/chatInput";
import { genieTurn } from "@/lib/genie";
import { forbidden, sameOrigin } from "@/lib/sameOrigin";
import { summarizeUIMessages } from "@/lib/turns";

export const maxDuration = 60;

/** Plain words for the user; the provider's own message stays in the server log. */
function explain(error: unknown): string {
  console.error("Genie turn failed", error);
  return "the AI service isn't answering right now. Nothing was ordered in this reply unless you see it under Your orders. Try again in a minute.";
}

/** The chat shows this text to the user as it is, after "Genie couldn't reply:". */
const refuse = (status: number, message: string) => new Response(message, { status });
const LOGGED_OUT = "you're logged out. Refresh the page to log in.";

export async function POST(req: Request) {
  if (!sameOrigin(req)) return forbidden();
  const token = await getToken();
  if (!token) return refuse(401, LOGGED_OUT);
  const { messages, problem } = readChat(await req.text());
  if (problem !== undefined) return refuse(400, problem);
  const [meRes, turnRes] = await Promise.all([
    backend("/api/me", {}, token).catch(() => null),
    backend("/api/chat/turn", { method: "POST" }, token).catch(() => null),
  ]);
  if (turnRes?.status === 429) return refuse(429, "you're sending messages very quickly. Try again in a minute.");
  if (meRes?.status === 401) return refuse(401, LOGGED_OUT);
  if (!meRes?.ok) return refuse(503, "Twiggy is waking up. Try again in a minute.");
  const profile = (await meRes.json()) as Profile;

  const { close, ...turn } = await genieTurn(API_URL, token, profile, summarizeUIMessages(messages), await visitorHeaders());
  const result = streamText({
    ...turn,
    messages: await convertToModelMessages(messages, { tools: turn.tools }), // with the tools, earlier results are short too
    onFinish: close,
    onError: close,
  });
  return createUIMessageStreamResponse({ stream: toUIMessageStream({ stream: result.stream, onError: explain }) });
}
