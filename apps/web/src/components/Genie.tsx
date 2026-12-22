"use client";

import { useChat } from "@ai-sdk/react";
import { useCallback, useEffect, useRef, useState } from "react";
import Markdown from "react-markdown";
import type { Profile } from "@/lib/backend";
import CartPanel, { type Cart, type Order } from "./CartPanel";
import ToolTrace from "./ToolTrace";

const TERMINAL = ["DELIVERED", "CANCELLED"];

const SUGGESTIONS = [
  "Something spicy under ₹300 that arrives in 30 minutes",
  "Get me a light lunch",
  "Chicken biryani for two",
  "Order my usual",
];

export default function Genie({ profile }: { profile: Profile }) {
  const { messages, sendMessage, status, error } = useChat();
  const [input, setInput] = useState("");
  const [cart, setCart] = useState<Cart | null>(null);
  const [orders, setOrders] = useState<Order[]>([]);
  const bottom = useRef<HTMLDivElement>(null);

  const refresh = useCallback(async () => {
    const [c, o] = await Promise.all([fetch("/api/proxy/cart"), fetch("/api/proxy/orders")]);
    if (c.ok) setCart(await c.json());
    if (o.ok) setOrders(await o.json());
  }, []);

  // Refresh the live cart whenever a tool finishes, and when a reply completes.
  const toolResults = messages.flatMap((m) => m.parts).filter((p) => "state" in p && p.state === "output-available").length;
  // Syncing with an external system (the API) after chat events; setState happens after the fetch resolves.
  // eslint-disable-next-line react-hooks/set-state-in-effect
  useEffect(() => { void refresh(); }, [toolResults, status, refresh]);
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
    bottom.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  const send = (text: string) => {
    if (!text.trim() || status === "streaming" || status === "submitted") return;
    void sendMessage({ text });
    setInput("");
  };
  const logout = async () => {
    await fetch("/api/session", { method: "DELETE" });
    window.location.reload();
  };

  return (
    <div className="flex h-screen flex-col md:flex-row">
      <section className="flex min-h-0 flex-1 flex-col">
        <header className="flex items-center justify-between border-b border-zinc-200 px-4 py-3 dark:border-zinc-800">
          <h1 className="text-xl font-bold">Twiggy <span className="text-orange-500">Genie</span></h1>
          <div className="flex items-center gap-3 text-xs text-zinc-500">
            <span>{profile.diet} · {profile.city} · no {profile.allergens.join(", ") || "allergens"} · ₹{profile.budget}</span>
            <button onClick={logout} className="underline">Log out</button>
          </div>
        </header>
        <div className="flex-1 space-y-4 overflow-y-auto p-4">
          {messages.length === 0 && (
            <div className="mt-10 space-y-3 text-center">
              <p className="text-zinc-500">Hi{profile.name ? ` ${profile.name}` : ""}! What would you like to eat?</p>
              <div className="flex flex-wrap justify-center gap-2">
                {SUGGESTIONS.map((s) => (
                  <button key={s} onClick={() => send(s)} className="rounded-full border border-zinc-300 px-3 py-1 text-sm dark:border-zinc-700">{s}</button>
                ))}
              </div>
            </div>
          )}
          {messages.map((m) => (
            <div key={m.id} className={m.role === "user" ? "flex justify-end" : ""}>
              <div className={m.role === "user" ? "max-w-[80%] rounded-2xl bg-orange-500 px-4 py-2 text-white" : "max-w-[90%] space-y-2"}>
                {m.parts.map((p, i) =>
                  p.type === "text" ? (m.role === "user" ? <p key={i} className="whitespace-pre-wrap">{p.text}</p>
                    : <div key={i} className="prose-chat space-y-2 [&_li]:ml-5 [&_ul]:list-disc"><Markdown>{p.text}</Markdown></div>)
                  : p.type === "dynamic-tool" ? <ToolTrace key={i} part={p} />
                  : null,
                )}
              </div>
            </div>
          ))}
          {(status === "submitted") && <p className="text-sm text-zinc-400">Genie is thinking…</p>}
          {error && <p className="text-sm text-red-600">Something went wrong: {error.message}. Try again.</p>}
          <div ref={bottom} />
        </div>
        <form onSubmit={(e) => { e.preventDefault(); send(input); }} className="flex gap-2 border-t border-zinc-200 p-3 dark:border-zinc-800">
          <input value={input} onChange={(e) => setInput(e.target.value)} placeholder="e.g. paneer something, not too spicy, under ₹250"
            className="flex-1 rounded-full border border-zinc-300 px-4 py-2 dark:border-zinc-700 dark:bg-zinc-900" />
          <button className="rounded-full bg-orange-500 px-5 font-semibold text-white disabled:opacity-50" disabled={status === "streaming" || status === "submitted"}>Send</button>
        </form>
      </section>
      <CartPanel cart={cart} orders={orders} onSay={send} />
    </div>
  );
}
