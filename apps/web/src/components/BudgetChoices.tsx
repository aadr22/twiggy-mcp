"use client";

import { ArrowLeftRight, X } from "lucide-react";
import { useState } from "react";
import { rupees } from "@/lib/rupees";
import type { Cart } from "./CartPanel";

type Warning = NonNullable<Cart["budget_warning"]>;
const choice = "flex min-h-11 w-full items-center gap-2 rounded-lg border border-line bg-raised px-3 py-2 text-left text-sm transition-colors hover:bg-panel disabled:opacity-50";
const whose = (person: string | null) => (person ? ` for ${person}` : "");

/** Over budget: swap a dish for a similar cheaper one, leave one out, or continue with "Review order" below. */
export default function BudgetChoices({ warning, budget, busy, onChanged }: { warning: Warning; budget: number; busy: boolean; onChanged: () => Promise<void> }) {
  const [working, setWorking] = useState(false);
  const [problem, setProblem] = useState("");
  const change = async (path: string, method: string, body: unknown) => {
    setWorking(true);
    const res = await fetch(`/api/proxy/${path}`, { method, body: JSON.stringify(body) }).catch(() => null);
    setProblem(res?.ok ? "" : "That didn't work. Try again.");
    await onChanged().catch(() => null);
    setWorking(false);
  };
  const off = busy || working;
  return (
    <section aria-label="Over budget" className="mt-3 rounded-lg bg-danger-soft p-3">
      <p role="status" className="font-semibold text-danger">{rupees(warning.over_by)} over your {rupees(budget)} budget</p>
      <ul className="mt-2 space-y-2">
        {warning.swaps.map((s) => (
          <li key={`swap-${s.dish_id}-${s.for_person}`}>
            <button disabled={off} className={choice} onClick={() => void change("cart/swap", "POST", { dish_id: s.dish_id, new_dish_id: s.new_dish_id, person: s.for_person })}>
              <ArrowLeftRight className="size-4 shrink-0" aria-hidden="true" />
              <span>Swap {s.name}{whose(s.for_person)} for {s.new_name}. New total {rupees(s.new_total)}</span>
            </button>
          </li>
        ))}
        {warning.leave_out.map((l) => (
          <li key={`out-${l.dish_id}-${l.for_person}`}>
            <button disabled={off} className={choice} onClick={() => void change(`cart/items/${l.dish_id}`, "PUT", { quantity: 0, person: l.for_person })}>
              <X className="size-4 shrink-0" aria-hidden="true" />
              <span>Leave out {l.name}{whose(l.for_person)}. New total {rupees(l.new_total)}</span>
            </button>
          </li>
        ))}
      </ul>
      {problem && <p role="alert" className="mt-2 text-sm text-danger">{problem}</p>}
    </section>
  );
}
