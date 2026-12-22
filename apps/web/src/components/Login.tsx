"use client";

import { useState } from "react";

const CITIES = ["Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Chennai", "Pune"];
const DIETS = [
  ["veg", "Vegetarian"],
  ["jain", "Jain"],
  ["eggetarian", "Eggetarian"],
  ["nonveg", "Non-veg"],
] as const;
const ALLERGENS = ["peanut", "tree_nut", "dairy", "gluten", "soy", "egg", "shellfish"];

export default function Login() {
  const [mode, setMode] = useState<"login" | "signup">("signup");
  const [form, setForm] = useState({
    email: "", password: "", name: "", diet: "veg", city: "Bengaluru", address: "", budget: 500,
    allergens: [] as string[],
  });
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(kind: "login" | "signup" | "demo") {
    setBusy(true);
    setError("");
    const body =
      kind === "login" ? { mode: kind, email: form.email, password: form.password }
      : kind === "demo" ? { mode: kind, diet: form.diet, allergens: form.allergens, city: form.city, budget: form.budget }
      : { mode: kind, ...form };
    const res = await fetch("/api/session", { method: "POST", body: JSON.stringify(body) });
    setBusy(false);
    if (res.ok) return window.location.reload();
    const data = await res.json().catch(() => ({}));
    setError(data.message ?? (Array.isArray(data.detail) ? data.detail[0]?.msg : "Something went wrong."));
  }

  const set = (k: string, v: unknown) => setForm((f) => ({ ...f, [k]: v }));
  const toggleAllergen = (a: string) =>
    set("allergens", form.allergens.includes(a) ? form.allergens.filter((x) => x !== a) : [...form.allergens, a]);
  const input = "w-full rounded-lg border border-zinc-300 bg-white px-3 py-2 text-sm dark:border-zinc-700 dark:bg-zinc-900";

  return (
    <main className="mx-auto flex min-h-screen max-w-md flex-col justify-center gap-4 p-6">
      <h1 className="text-3xl font-bold">
        Twiggy <span className="text-orange-500">Genie</span>
      </h1>
      <p className="text-sm text-zinc-500">Order food by chatting. Your diet and allergens are enforced on every order.</p>
      <div className="flex gap-2 text-sm">
        {(["signup", "login"] as const).map((m) => (
          <button key={m} onClick={() => setMode(m)}
            className={`rounded-full px-3 py-1 ${mode === m ? "bg-orange-500 text-white" : "bg-zinc-100 dark:bg-zinc-800"}`}>
            {m === "signup" ? "Sign up" : "Log in"}
          </button>
        ))}
      </div>
      <input className={input} placeholder="Email" type="email" value={form.email} onChange={(e) => set("email", e.target.value)} />
      <input className={input} placeholder="Password (8+ characters)" type="password" value={form.password}
        onChange={(e) => set("password", e.target.value)} />
      {mode === "signup" && (
        <>
          <input className={input} placeholder="Name" value={form.name} onChange={(e) => set("name", e.target.value)} />
          <div className="grid grid-cols-2 gap-2">
            <select className={input} value={form.diet} onChange={(e) => set("diet", e.target.value)}>
              {DIETS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
            </select>
            <select className={input} value={form.city} onChange={(e) => set("city", e.target.value)}>
              {CITIES.map((c) => <option key={c}>{c}</option>)}
            </select>
          </div>
          <input className={input} placeholder="Delivery address" value={form.address} onChange={(e) => set("address", e.target.value)} />
          <label className="text-sm">
            Default budget (₹)
            <input className={input} type="number" min={0} value={form.budget} onChange={(e) => set("budget", Number(e.target.value))} />
          </label>
          <div className="flex flex-wrap gap-2 text-xs">
            {ALLERGENS.map((a) => (
              <button key={a} type="button" onClick={() => toggleAllergen(a)}
                className={`rounded-full border px-2 py-1 ${form.allergens.includes(a) ? "border-red-500 bg-red-50 text-red-700 dark:bg-red-950" : "border-zinc-300 dark:border-zinc-700"}`}>
                {form.allergens.includes(a) ? "✕ " : ""}{a.replace("_", " ")}
              </button>
            ))}
          </div>
        </>
      )}
      {error && <p className="text-sm text-red-600">{error}</p>}
      <button disabled={busy} onClick={() => submit(mode)} className="rounded-lg bg-orange-500 py-2 font-semibold text-white disabled:opacity-50">
        {mode === "signup" ? "Create account" : "Log in"}
      </button>
      {mode === "signup" ? (
        <button disabled={busy} onClick={() => submit("demo")} className="text-sm text-zinc-500 underline">
          Try instantly as a guest (uses the diet, city and allergens above)
        </button>
      ) : (
        // The profile fields only show in sign-up mode, so send guests there to pick their diet first.
        <button onClick={() => setMode("signup")} className="text-sm text-zinc-500 underline">
          No account? Try as a guest
        </button>
      )}
    </main>
  );
}
