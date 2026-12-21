"use client";

export type CartLine = { dish_id: string; name: string; quantity: number; unit_price: number; line_total: number; spice_level: number; veg_type: string };
export type Cart = { restaurant_id: string | null; restaurant_name: string | null; items: CartLine[]; total: number; eta_minutes: number | null; budget: number; over_budget: boolean };
export type Order = { order_id: string; status: string; restaurant_name: string; total: number; expected_delivery_at: string; items: CartLine[] };

const STEPS = ["PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"];
const DOT: Record<string, string> = { veg: "border-green-600 text-green-600", egg: "border-amber-500 text-amber-500", nonveg: "border-red-600 text-red-600" };

export default function CartPanel({ cart, orders, onSay }: { cart: Cart | null; orders: Order[]; onSay: (t: string) => void }) {
  const live = orders.filter((o) => o.status !== "CANCELLED").slice(0, 2);
  return (
    <aside className="w-full space-y-4 overflow-y-auto border-l border-zinc-200 bg-zinc-50 p-4 md:w-80 dark:border-zinc-800 dark:bg-zinc-950">
      <h2 className="font-semibold">Your cart</h2>
      {!cart || cart.items.length === 0 ? (
        <p className="text-sm text-zinc-500">Empty. Ask Genie for something tasty.</p>
      ) : (
        <div className="space-y-2 text-sm">
          <p className="text-zinc-500">{cart.restaurant_name} · {cart.restaurant_id}</p>
          {cart.items.map((l) => (
            <div key={l.dish_id} className="flex justify-between gap-2">
              <span><span className={`mr-1 inline-block border px-0.5 text-[8px] ${DOT[l.veg_type]}`}>●</span>{l.quantity} × {l.name}{" "}
                <span className="text-zinc-400">{l.spice_level > 0 ? `spice ${l.spice_level}/5` : "mild"}</span></span>
              <span>₹{l.line_total}</span>
            </div>
          ))}
          <div className="flex justify-between border-t border-zinc-200 pt-2 font-semibold dark:border-zinc-800">
            <span>Total</span><span>₹{cart.total}</span>
          </div>
          <p className="text-xs text-zinc-500">ETA ~{cart.eta_minutes} min{cart.over_budget && <span className="text-amber-600"> · over your ₹{cart.budget} budget</span>}</p>
          <button onClick={() => onSay("Show me the order preview")} className="w-full rounded-lg bg-orange-500 py-1.5 text-white">Review order</button>
        </div>
      )}
      {live.length > 0 && <h2 className="pt-2 font-semibold">Orders</h2>}
      {live.map((o) => {
        const idx = STEPS.indexOf(o.status);
        return (
          <div key={o.order_id} className="space-y-1 rounded-lg border border-zinc-200 p-3 text-sm dark:border-zinc-800">
            <div className="flex justify-between"><span>{o.restaurant_name}</span><span>₹{o.total}</span></div>
            <div className="flex gap-1">
              {STEPS.map((s, i) => <div key={s} className={`h-1.5 flex-1 rounded ${i <= idx ? "bg-orange-500" : "bg-zinc-200 dark:bg-zinc-800"}`} />)}
            </div>
            <p className="text-xs text-zinc-500">{o.status.replaceAll("_", " ").toLowerCase()}</p>
          </div>
        );
      })}
    </aside>
  );
}
