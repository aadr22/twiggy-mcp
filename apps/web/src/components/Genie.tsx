"use client";

import { useChat } from "@ai-sdk/react";
import { useCallback, useEffect, useRef, useState } from "react";
import { ArrowUp, LogOut, ShoppingBag, Volume2, VolumeX } from "lucide-react";
import Markdown from "react-markdown";
import type { Profile } from "@/lib/backend";
import { MAX_USER_TEXT } from "@/lib/chatInput";
import type { Suggestion } from "@/lib/suggestions";
import { awaitingYes } from "@/lib/toolParts";
import { useSpeech } from "@/lib/useSpeech";
import type { Weather } from "@/lib/weather";
import Brand from "./Brand";
import CartPanel, { type Cart, type Order } from "./CartPanel";
import type { GroupLink } from "./GroupBox";
import ProfileDialog from "./ProfileDialog";
import ToolTrace from "./ToolTrace";
import VoiceButton from "./VoiceButton";

const FRIENDS_REFRESH_MS = 5000;
const TERMINAL = ["DELIVERED", "CANCELLED"];

const DIET_LABEL: Record<Profile["diet"], string> = { veg: "Vegetarian", jain: "Jain", eggetarian: "Eggetarian", nonveg: "Non-veg" };

type Props = { profile: Profile; suggestions: Suggestion[]; weather: Weather | null };

export default function Genie({ profile, suggestions, weather }: Props) {
  const { messages, sendMessage, status, error } = useChat();
  const [input, setInput] = useState("");
  const [cartOpen, setCartOpen] = useState(false);
  const [cart, setCart] = useState<Cart | null>(null);
  const [orders, setOrders] = useState<Order[]>([]);
  const [voiceProblem, setVoiceProblem] = useState("");
  const [link, setLink] = useState<GroupLink | null>(null);
  const speech = useSpeech();
  const box = useRef<HTMLInputElement>(null);
  const bottom = useRef<HTMLDivElement>(null);

  const refresh = useCallback(async () => {
    const [c, o, l] = await Promise.all(["cart", "orders", "group-link"].map((path) => fetch(`/api/proxy/${path}`)));
    if (c.ok) setCart(await c.json());
    if (o.ok) setOrders(await o.json());
    if (l.ok) setLink((await l.json()) as GroupLink | null);
  }, []);

  // Refresh the live cart whenever a tool finishes, and when a reply completes.
  const toolResults = messages.flatMap((m) => m.parts).filter((p) => "state" in p && p.state === "output-available").length;
  // Syncing with an external system (the API) after chat events; setState happens after the fetch resolves.
  // eslint-disable-next-line react-hooks/set-state-in-effect
  useEffect(() => { void refresh(); }, [toolResults, status, refresh]);
  const linkOpen = link !== null;
  // While a group link is open, friends change the cart from their own phones.
  useEffect(() => {
    if (!linkOpen) return;
    const timer = setInterval(() => { if (!document.hidden) void refresh().catch(() => null); }, FRIENDS_REFRESH_MS);
    return () => clearInterval(timer);
  }, [linkOpen, refresh]);
  // Live order tracking over Server-Sent Events: the API pushes each status change.
  const activeOrderId = orders.find((o) => !TERMINAL.includes(o.status))?.order_id;
  useEffect(() => {
    if (!activeOrderId) return;
    const stream = new EventSource(`/api/proxy/orders/${activeOrderId}/events`);
    stream.addEventListener("order", (e) => {
      const next = JSON.parse((e as MessageEvent<string>).data) as Order;
      setOrders((prev) => prev.map((o) => (o.order_id === next.order_id ? next : o)));
    });
    stream.addEventListener("end", () => stream.close());
    return () => stream.close();
  }, [activeOrderId]);
  useEffect(() => {
    const calm = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    bottom.current?.scrollIntoView({ behavior: calm ? "auto" : "smooth" });
  }, [messages, status]); // status: the yes/no buttons appear once the reply ends

  // Read each reply aloud once, when it is complete.
  const last = messages.at(-1);
  const reply = last?.role === "assistant" ? last.parts.map((p) => (p.type === "text" ? p.text : "")).join("\n").trim() : "";
  const replyId = status === "ready" && reply ? last?.id : undefined;
  const spoken = useRef<string | undefined>(undefined);
  const { on: speaking, say } = speech;
  useEffect(() => {
    if (!replyId || spoken.current === replyId) return;
    spoken.current = replyId;
    if (speaking) say(reply);
  }, [replyId, reply, speaking, say]);

  const busy = status === "streaming" || status === "submitted";
  const send = (text: string) => {
    if (!text.trim() || busy) return;
    speech.stop();
    void sendMessage({ text });
    setInput("");
    setCartOpen(false);
  };
  const logout = async () => {
    await fetch("/api/session", { method: "DELETE" });
    window.location.reload();
  };

  const cartCount = cart?.items.reduce((n, l) => n + l.quantity, 0) ?? 0;
  const facts = [DIET_LABEL[profile.diet], profile.city, `₹${profile.budget} budget`,
    ...profile.allergens.map((a) => `No ${a.replace("_", " ")}`)];

  return (
    <div className="flex h-dvh flex-col">
      <header className="flex shrink-0 items-center gap-3 bg-leaf px-4 py-2 text-on-leaf lg:px-6">
        <h1 className="text-xl"><Brand /></h1>
        <p className="ml-auto hidden truncate text-sm md:block">{facts.join(" · ")}</p>
        <button onClick={() => setCartOpen(true)} aria-label={`Open cart, ${cartCount} items`}
          className="ml-auto flex min-h-11 items-center gap-2 rounded-lg px-3 md:hidden">
          <ShoppingBag className="size-5" aria-hidden="true" /><span className="tabular-nums">{cartCount}</span>
        </button>
        <ProfileDialog profile={profile} />
        {speech.supported && (
          <button onClick={() => { speech.turn(!speaking); if (!speaking) say(reply || "I'll read my replies aloud."); }} aria-pressed={speaking}
            aria-label="Read replies aloud" title={speaking ? "Stop reading replies aloud" : "Read replies aloud"} className="grid size-11 place-items-center rounded-lg hover:bg-white/10">
            {speaking ? <Volume2 className="size-5" aria-hidden="true" /> : <VolumeX className="size-5" aria-hidden="true" />}
          </button>
        )}
        <button onClick={logout} aria-label="Log out" title="Log out" className="grid size-11 place-items-center rounded-lg hover:bg-white/10">
          <LogOut className="size-5" aria-hidden="true" />
        </button>
      </header>
      <div className="flex min-h-0 flex-1">
        <main className="flex min-w-0 flex-1 flex-col">
          <div className="flex-1 overflow-y-auto px-4 [scrollbar-width:thin] lg:px-6">
            <div className="mx-auto flex min-h-full max-w-3xl flex-col gap-5 py-4 lg:py-6">
              {messages.length === 0 && (
                <div className="my-auto py-6">
                  <h2 className="text-3xl font-bold leading-tight sm:text-5xl">
                    {profile.name ? `${profile.name}, what` : "What"} are you hungry for?
                  </h2>
                  <p className="mt-3 max-w-prose text-muted">
                    Genie only suggests food that fits your profile: {facts.join(", ")}. It always asks before it orders.
                  </p>
                  <ul className="mt-6 grid auto-rows-fr gap-2 sm:grid-cols-2">
                    {suggestions.map((s) => (
                      <li key={s.say}>
                        <button onClick={() => send(s.say)} className="h-full min-h-14 w-full rounded-lg bg-panel px-4 py-3 text-left font-medium transition-colors hover:bg-brand hover:text-on-brand">
                          <span className="block text-sm font-normal">{s.why}</span>{s.say}
                        </button>
                      </li>
                    ))}
                  </ul>
                  {weather && (
                    <p className="mt-3 text-sm text-muted">
                      {profile.city} is {weather.tempC}°C now. Weather by <a className="underline" href="https://open-meteo.com/" target="_blank" rel="noreferrer">Open-Meteo</a> (<a className="underline" href="https://creativecommons.org/licenses/by/4.0/" target="_blank" rel="noreferrer">CC BY 4.0</a>).
                    </p>
                  )}
                </div>
              )}
              <div role="log" aria-label="Conversation with Genie" className="flex flex-col gap-5">
                {messages.map((m) => m.role === "user" ? (
                  <p key={m.id} className="chat-text max-w-[85%] self-end whitespace-pre-wrap rounded-2xl rounded-br-sm bg-brand px-4 py-2.5 text-on-brand">
                    {m.parts.map((p) => (p.type === "text" ? p.text : "")).join("")}
                  </p>
                ) : (
                  <div key={m.id} className="space-y-1.5">
                    <p className="text-sm font-semibold text-brand-text">Genie (AI assistant)</p>
                    {m.parts.map((p, i) =>
                      p.type === "text" ? <div key={i} className="chat-text py-1"><Markdown disallowedElements={["img", "a"]} unwrapDisallowed>{p.text}</Markdown></div>
                      : p.type === "dynamic-tool" ? <ToolTrace key={i} part={p} />
                      : null,
                    )}
                  </div>
                ))}
              </div>
              {!busy && awaitingYes(messages) && (
                <div className="flex flex-wrap gap-2">
                  <button onClick={() => send("yes")} className="min-h-11 rounded-lg bg-brand px-5 font-semibold text-on-brand transition-colors hover:bg-brand-hover">Yes, go ahead</button>
                  <button onClick={() => send("No, don't order yet")} className="min-h-11 rounded-lg border border-line px-5 font-semibold transition-colors hover:bg-panel">Not yet</button>
                </div>
              )}
              {status === "submitted" && <p role="status" className="text-muted">Genie is thinking…</p>}
              {error && <p role="alert" className="rounded-lg bg-danger-soft px-4 py-3 text-danger">Genie couldn&apos;t reply: {error.message}</p>}
              <div ref={bottom} />
            </div>
          </div>
          <form onSubmit={(e) => { e.preventDefault(); send(input); }} className="shrink-0 border-t border-line px-4 py-3 lg:px-6">
            {voiceProblem && <p role="alert" className="mx-auto mb-2 max-w-3xl text-sm text-danger">{voiceProblem}</p>}
            <div className="mx-auto flex max-w-3xl gap-2">
              <input ref={box} value={input} onChange={(e) => setInput(e.target.value)} maxLength={MAX_USER_TEXT} aria-label="Message Genie" placeholder="Paneer, not too spicy, under ₹250"
                className="min-h-12 min-w-0 flex-1 rounded-lg border border-muted bg-raised px-4 placeholder:text-muted" />
              <VoiceButton disabled={busy} onStart={speech.listenFirst} onText={setInput} onDone={() => box.current?.focus()} onProblem={setVoiceProblem} />
              <button disabled={busy || !input.trim()} aria-label="Send message"
                className="grid size-12 shrink-0 place-items-center rounded-lg bg-brand text-on-brand transition-colors hover:bg-brand-hover disabled:opacity-50">
                <ArrowUp className="size-5" aria-hidden="true" />
              </button>
            </div>
          </form>
        </main>
        <CartPanel cart={cart} orders={orders} busy={busy} open={cartOpen} onClose={() => setCartOpen(false)} onSay={send}
          link={link} onLink={(next) => { setLink(next); void refresh(); }} onChanged={refresh} />
      </div>
    </div>
  );
}
