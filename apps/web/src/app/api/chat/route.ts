import { convertToModelMessages, createUIMessageStreamResponse, streamText, toUIMessageStream, type UIMessage } from "ai";
import { API_URL, backend, getToken, type Profile } from "@/lib/backend";
import { genieTurn } from "@/lib/genie";
import { summarizeUIMessages } from "@/lib/turns";

export const maxDuration = 60;

/** Plain words for the user; the provider's own message stays in the server log. */
function explain(error: unknown): string {
  console.error("Genie turn failed", error);
  return "the AI service isn't answering right now. Nothing was ordered in this reply unless you see it under Your orders.";
}

export async function POST(req: Request) {
  const token = await getToken();
  if (!token) return Response.json({ error: "unauthorized" }, { status: 401 });
  const meRes = await backend("/api/me", {}, token).catch(() => null);
  if (!meRes?.ok) return Response.json({ error: "unauthorized" }, { status: 401 });
  const profile = (await meRes.json()) as Profile;

  const { messages }: { messages: UIMessage[] } = await req.json();
  const { close, ...turn } = await genieTurn(API_URL, token, profile, summarizeUIMessages(messages));
  const result = streamText({
    ...turn,
    messages: await convertToModelMessages(messages),
    onFinish: close,
    onError: close,
  });
  return createUIMessageStreamResponse({ stream: toUIMessageStream({ stream: result.stream, onError: explain }) });
}
