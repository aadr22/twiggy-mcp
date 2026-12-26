import { Check } from "lucide-react";
import { ALLERGENS, DIETS, type Diet } from "@/lib/profileOptions";

type Props = { diet: Diet; allergens: string[]; onDiet: (diet: Diet) => void; onAllergens: (allergens: string[]) => void };

export default function DietFields({ diet, allergens, onDiet, onAllergens }: Props) {
  const toggle = (a: string) => onAllergens(allergens.includes(a) ? allergens.filter((x) => x !== a) : [...allergens, a]);
  return (
    <>
      <fieldset>
        <legend className="block text-sm font-semibold">What do you eat?</legend>
        <div className="mt-1.5 grid grid-cols-2 gap-2">
          {DIETS.map(([v, l]) => (
            <label key={v} className="flex min-h-11 cursor-pointer items-center gap-2 rounded-lg border border-muted px-3 has-checked:border-brand-text has-checked:ring-1 has-checked:ring-brand-text">
              <input type="radio" name="diet" value={v} checked={diet === v} onChange={() => onDiet(v)} className="size-4 accent-brand-text" />{l}
            </label>
          ))}
        </div>
      </fieldset>
      <fieldset>
        <legend className="block text-sm font-semibold">Any allergies?</legend>
        <div className="mt-1.5 flex flex-wrap gap-2">
          {ALLERGENS.map((a) => {
            const on = allergens.includes(a);
            return (
              <button key={a} type="button" aria-pressed={on} onClick={() => toggle(a)}
                className={`inline-flex min-h-11 items-center gap-1.5 rounded-lg border px-3 capitalize transition-colors ${on ? "border-danger bg-danger-soft font-semibold text-danger" : "border-muted hover:bg-panel"}`}>
                {on && <Check className="size-4" aria-hidden="true" />}{a.replace("_", " ")}
              </button>
            );
          })}
        </div>
      </fieldset>
    </>
  );
}
