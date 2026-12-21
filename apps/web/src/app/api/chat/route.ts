import { createGoogleGenerativeAI } from "@ai-sdk/google";
import { createMCPClient } from "@ai-sdk/mcp";
import {
  convertToModelMessages,
  createUIMessageStreamResponse,
  isStepCount,
  streamText,
  toUIMessageStream,
  type UIMessage,
} from "ai";
import { gatedTools, systemPrompt } from "@/lib/agent";
import { API_URL, backend, getToken, type Profile } from "@/lib/backend";

export const maxDuration = 60;

const MAX_STEPS = 8;
const google = createGoogleGenerativeAI({ apiKey: process.env.GEMINI_API_KEY });
const MODEL = process.env.GENIE_MODEL ?? "gemini-flash-lite-latest";

function lastUserText(messages: UIMessage[]): string {
  const last = [...messages].reverse().find((m) => m.role === "user");
  return (last?.parts ?? []).map((p) => (p.type === "text" ? p.text : "")).join(" ").trim();
}

export async function POST(req: Request) {
  const token = await getToken();
  if (!token) return Response.json({ error: "unauthorized" }, { status: 401 });
  const meRes = await backend("/api/me", {}, token);
  if (!meRes.ok) return Response.json({ error: "unauthorized" }, { status: 401 });
  const profile = (await meRes.json()) as Profile;

  const { messages }: { messages: UIMessage[] } = await req.json();
  const mcp = await createMCPClient({
    transport: { type: "http", url: `${API_URL}/mcp`, headers: { Authorization: `Bearer ${token}` } },
  });
  const tools = await mcp.tools();
  for (const name of gatedTools(lastUserText(messages))) delete tools[name];

  const result = streamText({
    model: google(MODEL),
    system: systemPrompt(profile),
    messages: await convertToModelMessages(messages),
    tools,
    stopWhen: isStepCount(MAX_STEPS),
    onFinish: async () => {
      await mcp.close();
    },
    onError: async () => {
      await mcp.close();
    },
  });
  return createUIMessageStreamResponse({ stream: toUIMessageStream({ stream: result.stream }) });
}
