import type { UIMessage } from "ai";

export const MAX_USER_TEXT = 2000;
const MAX_MESSAGES = 200;
const MAX_CHARS = 600_000;
const TOO_LONG = "this chat has become very long. Refresh the page to start a new one; your cart stays.";
const UNREADABLE = "that message couldn't be read. Refresh the page and try again.";

/**
 * What the browser may send as conversation. Files are not on the list on purpose: the AI SDK downloads their
 * address on our server, so a visitor could point it at anything the server can reach.
 */
const PARTS = new Map([
  ["user", ["text"]],
  ["assistant", ["text", "reasoning", "step-start", "dynamic-tool"]],
]);

type Checked = { messages: UIMessage[]; problem?: undefined } | { messages?: undefined; problem: string };

/** The conversation if Genie can safely read it, or what to tell the user. */
export function readChat(body: string): Checked {
  if (body.length > MAX_CHARS) return { problem: TOO_LONG };
  const messages = parse(body);
  if (!Array.isArray(messages) || messages.length === 0 || !messages.every(isMessage)) return { problem: UNREADABLE };
  if (messages.length > MAX_MESSAGES) return { problem: TOO_LONG };
  if (messages.some((m) => m.role === "user" && textLength(m) > MAX_USER_TEXT)) return { problem: `please keep each message under ${MAX_USER_TEXT} characters.` };
  return { messages };
}

function parse(body: string): unknown {
  try {
    return (JSON.parse(body) as { messages?: unknown } | null)?.messages;
  } catch {
    return null;
  }
}

function isMessage(m: unknown): m is UIMessage {
  const { role, parts } = (m ?? {}) as { role?: string; parts?: unknown };
  const allowed = PARTS.get(role ?? "");
  return allowed !== undefined && Array.isArray(parts) && parts.every((p) => isPart(p, allowed));
}

function isPart(p: unknown, allowed: string[]): boolean {
  const { type, text } = (p ?? {}) as { type?: string; text?: unknown };
  return allowed.includes(type ?? "") && (type !== "text" || typeof text === "string");
}

const textLength = (m: UIMessage) => m.parts.reduce((n, p) => n + (p.type === "text" ? p.text.length : 0), 0);
