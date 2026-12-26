"use client";

import { useRef, useState } from "react";
import { UserRound } from "lucide-react";
import type { Profile } from "@/lib/backend";
import { CITIES } from "@/lib/profileOptions";
import DietFields from "./DietFields";

const field = "mt-1.5 min-h-11 w-full rounded-lg border border-muted bg-raised px-3 text-base font-normal";
const label = "block text-sm font-semibold";

/** Edit the profile the server checks every dish against. The page reloads so the next message uses the new rules. */
export default function ProfileDialog({ profile }: { profile: Profile }) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [form, setForm] = useState(profile);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const set = (change: Partial<Profile>) => setForm((f) => ({ ...f, ...change }));

  const save = async () => {
    setBusy(true);
    const { name, diet, allergens, city, address, budget } = form;
    const res = await fetch("/api/proxy/me", { method: "PUT", body: JSON.stringify({ name, diet, allergens, city, address, budget }) }).catch(() => null);
    if (res?.ok) return window.location.reload();
    setBusy(false);
    setError("Couldn't save your profile. Try again in a minute.");
  };

  return (
    <>
      <button onClick={() => { setForm(profile); setError(""); dialog.current?.showModal(); }} aria-label="Edit your profile" title="Edit your profile"
        className="grid size-11 place-items-center rounded-lg hover:bg-white/10">
        <UserRound className="size-5" aria-hidden="true" />
      </button>
      <dialog ref={dialog} aria-label="Your profile" className="m-auto w-full max-w-md rounded-lg bg-page p-6 text-ink backdrop:bg-black/50">
        <form onSubmit={(e) => { e.preventDefault(); void save(); }} className="space-y-5">
          <h2 className="text-2xl font-bold">Your profile</h2>
          <label className={label}>Name
            <input className={field} autoComplete="name" value={form.name} onChange={(e) => set({ name: e.target.value })} />
          </label>
          <label className={label}>Delivery address
            <input className={field} autoComplete="street-address" value={form.address} onChange={(e) => set({ address: e.target.value })} />
          </label>
          <DietFields diet={form.diet} allergens={form.allergens} onDiet={(diet) => set({ diet })} onAllergens={(allergens) => set({ allergens })} />
          <div className="grid grid-cols-2 gap-3">
            <label className={label}>City
              <select className={field} value={form.city} onChange={(e) => set({ city: e.target.value })}>
                {CITIES.map((c) => <option key={c}>{c}</option>)}
              </select>
            </label>
            <label className={label}>Budget per order (₹)
              <input className={field} type="number" inputMode="numeric" min={0} value={form.budget} onChange={(e) => set({ budget: Number(e.target.value) })} />
            </label>
          </div>
          {error && <p role="alert" className="rounded-lg bg-danger-soft px-4 py-3 text-danger">{error}</p>}
          <div className="flex gap-2">
            <button disabled={busy} className="min-h-11 flex-1 rounded-lg bg-brand font-semibold text-on-brand transition-colors hover:bg-brand-hover disabled:opacity-50">{busy ? "Saving…" : "Save and start a new chat"}</button>
            <button type="button" onClick={() => dialog.current?.close()} className="min-h-11 rounded-lg border border-line px-5 font-semibold transition-colors hover:bg-panel">Cancel</button>
          </div>
        </form>
      </dialog>
    </>
  );
}
