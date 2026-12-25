import { Suspense } from "react";
import Genie from "@/components/Genie";
import Login from "@/components/Login";
import Waking from "@/components/Waking";
import { backend, getToken, type Profile } from "@/lib/backend";
import { sessionState } from "@/lib/session";
import { suggestionsFor } from "@/lib/suggestionsFor";

async function Session() {
  const token = await getToken();
  const res = token ? await backend("/api/me", {}, token).catch(() => null) : null;
  const state = sessionState(Boolean(token), res?.status ?? null);
  if (state === "waking") return <Waking />;
  if (!token || !res || state === "signed-out") return <Login />;
  const profile = (await res.json()) as Profile;
  const { cards, weather } = await suggestionsFor(profile, token);
  return <Genie profile={profile} suggestions={cards} weather={weather} />;
}

export default function Home() {
  return (
    <Suspense fallback={<p role="status" className="grid min-h-dvh place-items-center text-muted">Loading Genie…</p>}>
      <Session />
    </Suspense>
  );
}
