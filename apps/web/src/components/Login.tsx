"use client";

import { MessageCircle, ShieldCheck, Timer } from "lucide-react";
import { useEffect, useState } from "react";
import { CITIES, type Diet } from "@/lib/profileOptions";
import Brand from "./Brand";
import DietFields from "./DietFields";

const MODES = [["demo", "Guest"], ["signup", "Sign up"], ["login", "Log in"]] as const;
type Mode = (typeof MODES)[number][0];
const SUBMIT: Record<Mode, string> = { demo: "Start ordering as a guest", signup: "Create account", login: "Log in" };
const PROMISES = [
  [ShieldCheck, "Your diet and allergens are checked on every dish."],
  [MessageCircle, "Nothing is ordered until you say yes."],
  [Timer, "Follow your order live, from kitchen to door."],
] as const;
export default function Login() {
  const [mode, setMode] = useState<Mode>("demo");
  const [form, setForm] = useState({
    email: "", password: "", name: "", diet: "veg" as Diet, city: "Bengaluru", address: "", budget: 500,
    allergens: [] as string[],
  });
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  useEffect(() => { void fetch("/api/warm").catch(() => null); }, []);

  async function submit(kind: Mode) {
    setBusy(true);
    setError("");
    const body =
      kind === "login" ? { mode: kind, email: form.email, password: form.password }
      : kind === "demo" ? { mode: kind, diet: form.diet, allergens: form.allergens, city: form.city, budget: form.budget }
      : { mode: kind, ...form };
    const res = await fetch("/api/session", { method: "POST", body: JSON.stringify(body) }).catch(() => null);
    if (res?.ok) return window.location.reload();
    setBusy(false);
    if (!res) return setError("Couldn't reach Twiggy. Check your connection and try again.");
    const data = await res.json().catch(() => ({}));
    setError(data.message ?? (Array.isArray(data.detail) ? data.detail[0]?.msg : "Something went wrong."));
  }

  const set = (k: string, v: unknown) => setForm((f) => ({ ...f, [k]: v }));
  const field = "mt-1.5 min-h-11 w-full rounded-lg border border-muted bg-raised px-3 text-base font-normal";
  const label = "block text-sm font-semibold";

  return (
    <main className="grid min-h-dvh lg:grid-cols-2">
      <section className="flex flex-col justify-between gap-6 bg-leaf p-6 text-on-leaf lg:p-12">
        <Brand className="text-xl" />
        <div>
          <h1 className="max-w-lg text-4xl font-bold leading-[1.05] sm:text-5xl lg:text-7xl">Say what you&apos;re craving.</h1>
          <ul className="mt-8 hidden space-y-4 text-lg lg:block">
            {PROMISES.map(([Icon, text]) => (
              <li key={text} className="flex items-center gap-3"><Icon className="size-6 shrink-0 text-brand" aria-hidden="true" />{text}</li>
            ))}
          </ul>
        </div>
        <p className="hidden text-sm lg:block">Genie is an AI assistant. Restaurants and orders here are simulated.</p>
      </section>
      <section className="flex items-center justify-center p-6 lg:p-12">
        <form onSubmit={(e) => { e.preventDefault(); void submit(mode); }} className="w-full max-w-md space-y-5">
          <div className="grid grid-cols-3 gap-1 rounded-lg bg-panel p-1" role="group" aria-label="How do you want to start?">
            {MODES.map(([m, text]) => (
              <button key={m} type="button" aria-pressed={mode === m} onClick={() => { setMode(m); setError(""); }}
                className={`min-h-11 rounded-md font-semibold transition-colors ${mode === m ? "bg-raised shadow-sm" : "text-muted hover:text-ink"}`}>
                {text}
              </button>
            ))}
          </div>
          {mode !== "demo" && (
            <>
              <label className={label}>Email
                <input className={field} type="email" autoComplete="email" required value={form.email} onChange={(e) => set("email", e.target.value)} />
              </label>
              <label className={label}>Password
                <input className={field} type="password" autoComplete={mode === "login" ? "current-password" : "new-password"} required minLength={8}
                  value={form.password} onChange={(e) => set("password", e.target.value)} />
                {mode === "signup" && <span className="mt-1 block font-normal text-muted">At least 8 characters</span>}
              </label>
            </>
          )}
          {mode === "signup" && (
            <>
              <label className={label}>Name
                <input className={field} autoComplete="name" value={form.name} onChange={(e) => set("name", e.target.value)} />
              </label>
              <label className={label}>Delivery address
                <input className={field} autoComplete="street-address" value={form.address} onChange={(e) => set("address", e.target.value)} />
              </label>
            </>
          )}
          {mode !== "login" && (
            <>
              <DietFields diet={form.diet} allergens={form.allergens} onDiet={(d) => set("diet", d)} onAllergens={(a) => set("allergens", a)} />
              <div className="grid grid-cols-2 gap-3">
                <label className={label}>City
                  <select className={field} value={form.city} onChange={(e) => set("city", e.target.value)}>
                    {CITIES.map((c) => <option key={c}>{c}</option>)}
                  </select>
                </label>
                <label className={label}>Budget per order (₹)
                  <input className={field} type="number" inputMode="numeric" min={0} value={form.budget} onChange={(e) => set("budget", Number(e.target.value))} />
                </label>
              </div>
            </>
          )}
          {error && <p role="alert" className="rounded-lg bg-danger-soft px-4 py-3 text-danger">{error}</p>}
          <button disabled={busy} className="min-h-12 w-full rounded-lg bg-brand text-lg font-semibold text-on-brand transition-colors hover:bg-brand-hover disabled:opacity-50">
            {busy ? "One moment…" : SUBMIT[mode]}
          </button>
        </form>
      </section>
    </main>
  );
}
