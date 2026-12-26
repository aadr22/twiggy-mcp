"use client";

import { Minus, Search, Users } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import type { Diet } from "@/lib/profileOptions";
import { rupees } from "@/lib/rupees";
import Brand from "./Brand";
import DietFields from "./DietFields";
import FoodMark from "./FoodMark";

type Item = { dish_id: string; name: string; quantity: number; shared: boolean; mine: number; price: number; veg_type: string };
type Dish = { dish_id: string; name: string; restaurant_name: string; price: number; veg_type: string; spice_level: number; safe_for_all: boolean };
type View = { host: string; status: "open" | "ordered" | "closed" | "expired"; joined: boolean; you: { name: string } | null;
  restaurant_name: string | null; items: Item[]; people: number; total: number; your_share: number; needs_change: boolean };
type Result<T> = { data: T; error?: undefined } | { data?: undefined; error: string };

const REFRESH_MS = 5000;
const ENDED: Record<Exclude<View["status"], "open">, (host: string) => string> = {
  ordered: (host) => `${host} placed the order. Food is on its way!`,
  closed: (host) => `${host} ended this group order.`,
  expired: () => "This link has expired. Ask for a new one.",
};

const hostName = (view: View) => view.host || "Your friend";

async function call<T>(url: string, body?: unknown): Promise<Result<T>> {
  const res = await fetch(url, body === undefined ? undefined : { method: "POST", body: JSON.stringify(body) }).catch(() => null);
  const data = await res?.json().catch(() => null);
  if (res?.ok) return { data };
  return { error: data?.message ?? "Couldn't reach Twiggy. Check your connection." };
}

function JoinForm({ view, busy, onJoin }: { view: View; busy: boolean; onJoin: (p: { name: string; diet: Diet; allergens: string[] }) => void }) {
  const [name, setName] = useState("");
  const [diet, setDiet] = useState<Diet>("veg");
  const [allergens, setAllergens] = useState<string[]>([]);
  return (
    <form onSubmit={(e) => { e.preventDefault(); onJoin({ name, diet, allergens }); }} className="space-y-5">
      <div>
        <h1 className="text-3xl font-bold leading-tight">Join {view.host || "your friend"}&apos;s order</h1>
        <p className="mt-2 text-muted">Add what you&apos;d like. You&apos;ll only see dishes that fit your diet and allergies.</p>
      </div>
      <label className="block text-sm font-semibold">Your name
        <input required maxLength={24} autoComplete="given-name" value={name} onChange={(e) => setName(e.target.value)}
          className="mt-1.5 min-h-11 w-full rounded-lg border border-muted bg-raised px-3 text-base font-normal" />
      </label>
      <DietFields diet={diet} allergens={allergens} onDiet={setDiet} onAllergens={setAllergens} />
      <p className="text-sm text-muted">{hostName(view)} will see your name, diet and allergies.</p>
      <button disabled={busy} className="min-h-12 w-full rounded-lg bg-brand text-lg font-semibold text-on-brand transition-colors hover:bg-brand-hover disabled:opacity-50">
        {busy ? "One moment…" : "Join the order"}
      </button>
    </form>
  );
}

function SharedCart({ view, busy, onRemove }: { view: View; busy: boolean; onRemove: (item: Item) => void }) {
  const sections = [
    { title: "Shared by everyone", items: view.items.filter((i) => i.shared) },
    { title: "Just for you", items: view.items.filter((i) => !i.shared) },
  ];
  return (
    <section aria-label="Group cart" className="rounded-lg bg-panel p-4">
      <p className="flex items-center gap-2 font-semibold"><Users className="size-4" aria-hidden="true" /> {view.people} people{view.restaurant_name && ` · ${view.restaurant_name}`}</p>
      {view.total === 0 ? <p className="mt-2 text-muted">Nothing here yet. Your pick chooses the restaurant.</p> : (
        <>
          {sections.map(({ title, items }) => items.length > 0 && (
            <section key={title} aria-label={title} className="mt-3">
              <h2 className="text-sm font-semibold text-muted">{title}</h2>
              <ul className="mt-1.5 space-y-2">
                {items.map((i) => (
                  <li key={i.dish_id} className="flex items-start gap-2">
                    <FoodMark type={i.veg_type} />
                    <span className="min-w-0 flex-1">{i.quantity} × {i.name}{i.shared && i.mine > 0 && <span className="block text-sm text-muted">{i.mine} from you</span>}</span>
                    <span className="tabular-nums">{rupees(i.price * i.quantity)}</span>
                    {i.mine > 0 && (
                      <button disabled={busy} onClick={() => onRemove(i)} aria-label={`Remove one ${i.name}`}
                        className="-my-2 grid size-11 place-items-center rounded-lg border border-line bg-raised disabled:opacity-50"><Minus className="size-4" aria-hidden="true" /></button>
                    )}
                  </li>
                ))}
              </ul>
            </section>
          ))}
          <p className="mt-3 border-t border-dashed border-line pt-3 font-bold tabular-nums">Your share {rupees(view.your_share)}<span className="font-normal text-muted"> of {rupees(view.total)}</span></p>
        </>
      )}
      {view.needs_change && <p className="mt-2 text-sm text-danger">Something here isn&apos;t safe for everyone. {hostName(view)} has to swap it before ordering.</p>}
    </section>
  );
}

export default function JoinGroup({ token }: { token: string }) {
  const base = `/api/join/${encodeURIComponent(token)}`;
  const [view, setView] = useState<View | null>(null);
  const [dishes, setDishes] = useState<Dish[] | null>(null);
  const [query, setQuery] = useState("");
  const [problem, setProblem] = useState("");
  const [busy, setBusy] = useState(false);

  const refresh = useCallback(async () => {
    const r = await call<View>(base);
    if (r.data) setView(r.data);
    return r.error ?? "";
  }, [base]);
  useEffect(() => {
    let live = true;
    const tick = async () => {
      if (document.hidden) return;
      const error = await refresh();
      if (live) setProblem((old) => error || (old.startsWith("Twiggy is waking") || old.startsWith("Couldn't reach") ? "" : old));
    };
    void tick();
    const timer = setInterval(() => void tick(), REFRESH_MS);
    return () => { live = false; clearInterval(timer); };
  }, [refresh]);

  const open = view?.status === "open" && view.joined;
  // The choice depends on the restaurant and on who has joined, so look again when either changes.
  useEffect(() => {
    if (!open) return;
    let live = true;
    const timer = setTimeout(async () => {
      const r = await call<Dish[]>(`${base}/dishes?query=${encodeURIComponent(query)}`);
      if (live && r.data) setDishes(r.data);
    }, 250);
    return () => { live = false; clearTimeout(timer); };
  }, [open, base, query, view?.restaurant_name, view?.people]);

  const act = async (path: string, body: unknown) => {
    setBusy(true);
    const r = await call<unknown>(`${base}${path}`, body);
    setProblem(r.error ?? "");
    await refresh();
    setBusy(false);
  };

  return (
    <div className="flex min-h-dvh flex-col">
      <header className="bg-leaf px-4 py-3 text-xl text-on-leaf"><Brand /></header>
      <main className="mx-auto w-full max-w-md flex-1 space-y-5 p-4 py-6">
        {problem && <p role="alert" className="rounded-lg bg-danger-soft px-4 py-3 text-danger">{problem}</p>}
        {!view && !problem && <p role="status" className="text-muted">Opening the group order…</p>}
        {view && view.status !== "open" && <h1 role="status" className="py-10 text-center text-2xl font-bold">{ENDED[view.status](hostName(view))}</h1>}
        {view?.status === "open" && !view.joined && <JoinForm view={view} busy={busy} onJoin={(p) => void act("", p)} />}
        {open && (
          <>
            <div>
              <h1 className="text-3xl font-bold leading-tight">{view.you?.name}, add your dishes</h1>
              <p className="mt-2 text-muted">{hostName(view)} places the order when everyone is ready. &quot;For me&quot; is your own dish. &quot;Share&quot; is for the whole group, so it shows only on dishes everyone can eat.</p>
            </div>
            <SharedCart view={view} busy={busy} onRemove={({ dish_id, shared }) => void act("/remove", { dish_id, shared })} />
            <label className="flex min-h-12 items-center gap-2 rounded-lg border border-muted bg-raised px-3 focus-within:outline-3 focus-within:outline-brand-text">
              <Search className="size-5 text-muted" aria-hidden="true" />
              <input value={query} onChange={(e) => setQuery(e.target.value)} aria-label="Search dishes" placeholder="Search dishes" className="min-h-11 min-w-0 flex-1 bg-transparent outline-none" />
            </label>
            {dishes?.length === 0 && <p className="text-muted">No dish that fits your diet and allergies matches.</p>}
            <ul className="divide-y divide-line">
              {dishes?.map((d) => (
                <li key={d.dish_id} className="flex items-center gap-3 py-2.5">
                  <FoodMark type={d.veg_type} />
                  <div className="min-w-0 flex-1">
                    <p className="leading-snug">{d.name}</p>
                    <p className="text-sm text-muted">{rupees(d.price)}{d.spice_level > 0 && ` · Spice ${d.spice_level}/5`}{!view.restaurant_name && ` · ${d.restaurant_name}`}</p>
                  </div>
                  <div className="flex shrink-0 gap-2">
                    {d.safe_for_all && (
                      <button disabled={busy} onClick={() => void act("/add", { dish_id: d.dish_id, shared: true })} aria-label={`Share ${d.name} with everyone`}
                        className="min-h-11 rounded-lg border border-line bg-raised px-3 text-sm font-semibold transition-colors hover:bg-panel disabled:opacity-50">Share</button>
                    )}
                    <button disabled={busy} onClick={() => void act("/add", { dish_id: d.dish_id, shared: false })} aria-label={`Add ${d.name} for me`}
                      className="min-h-11 rounded-lg bg-brand px-3 text-sm font-semibold text-on-brand transition-colors hover:bg-brand-hover disabled:opacity-50">For me</button>
                  </div>
                </li>
              ))}
            </ul>
          </>
        )}
      </main>
    </div>
  );
}
