"use client";

import { Check, Link2, Share2, Users, X } from "lucide-react";
import { useState } from "react";
import type { Cart } from "./CartPanel";

const secondary = "inline-flex min-h-11 items-center gap-2 text-sm font-semibold underline disabled:opacity-50";

/** The open invitation, and the friends who joined with it. */
export type GroupLink = { token: string; friends?: string[] };

type Props = { cart: Cart; busy: boolean; link: GroupLink | null; onLink: (link: GroupLink | null) => void; onSay: (t: string) => void };

/** Who else is eating, and the link friends use to add their own dishes. The server checks shared dishes against everyone. */
export default function GroupBox({ cart, busy, link, onLink, onSay }: Props) {
  const [copied, setCopied] = useState(false);
  const [working, setWorking] = useState(false);
  const [problem, setProblem] = useState("");
  const group = cart.group ?? [];
  const url = link && `${window.location.origin}/join/${link.token}`;

  const request = async (path: string, body?: unknown) => {
    setWorking(true);
    const res = await fetch(`/api/proxy/${path}`, { method: "POST", body: JSON.stringify(body) }).catch(() => null);
    setWorking(false);
    setProblem(res?.ok ? "" : "That didn't work. Try again in a minute.");
    return res?.ok ? res : null;
  };
  const start = async () => {
    const res = await request("group-link");
    if (res) onLink((await res.json()) as GroupLink);
  };
  const remove = async (name: string) => {
    const res = await request("group-link/remove", { name });
    if (res) onLink((await res.json()) as GroupLink | null);
  };
  const end = async () => { if (await request("group-link/end")) onLink(null); };
  const share = async () => {
    if (!url) return;
    if (navigator.share) return navigator.share({ title: "Join my Twiggy order", url }).catch(() => undefined); // closed without sharing
    try {
      await navigator.clipboard.writeText(url);
      setCopied(true);
    } catch {
      setProblem("Couldn't copy. Press and hold the link to copy it.");
    }
  };

  if (!link && group.length === 0) {
    return (
      <>
        <button disabled={working} onClick={() => void start()} className="mb-3 flex min-h-11 w-full items-center justify-center gap-2 rounded-lg border border-line bg-raised font-semibold transition-colors hover:bg-panel disabled:opacity-50">
          <Users className="size-4" aria-hidden="true" /> Order with friends
        </button>
        {problem && <p role="alert" className="mb-3 text-sm text-danger">{problem}</p>}
      </>
    );
  }
  return (
    <section aria-label="Group order" className="mb-3 rounded-lg bg-raised p-4">
      <p className="flex items-center gap-2 font-semibold"><Users className="size-4" aria-hidden="true" />
        {group.length === 0 ? "Waiting for friends to join" : cart.conflicts?.length ? "Not safe for everyone yet" : `Ordering for ${cart.people}`}
      </p>
      <ul className="mt-2 space-y-1 text-sm text-muted">
        {group.map((p, i) => (
          <li key={i} className="flex items-center gap-2">
            <span className="min-w-0 flex-1"><span className="text-ink">{p.name}</span>: {[p.diet, ...p.allergens.map((a) => `no ${a.replace("_", " ")}`)].join(", ")}</span>
            {link?.friends?.includes(p.name) && (
              <button disabled={working} onClick={() => void remove(p.name)} aria-label={`Remove ${p.name} and their dishes`} title={`Remove ${p.name}`}
                className="-my-1 grid size-11 shrink-0 place-items-center rounded-lg text-ink hover:bg-panel disabled:opacity-50"><X className="size-4" aria-hidden="true" /></button>
            )}
          </li>
        ))}
      </ul>
      {cart.conflicts?.map((c) => <p key={c} className="mt-2 text-sm text-danger">{c}</p>)}
      {url && (
        <>
          <p className="mt-3 flex items-start gap-2 rounded-lg bg-panel p-3 text-sm"><Link2 className="mt-0.5 size-4 shrink-0" aria-hidden="true" /><span className="min-w-0 break-all">{url}</span></p>
          <button onClick={() => void share()} className="mt-2 flex min-h-11 w-full items-center justify-center gap-2 rounded-lg bg-brand font-semibold text-on-brand transition-colors hover:bg-brand-hover">
            {copied ? <Check className="size-4" aria-hidden="true" /> : <Share2 className="size-4" aria-hidden="true" />}{copied ? "Link copied" : "Share the link"}
          </button>
          <p className="mt-2 text-sm text-muted">Shared dishes are safe for everyone. Each friend can also add their own. Only you can place the order.</p>
        </>
      )}
      {problem && <p role="alert" className="mt-2 text-sm text-danger">{problem}</p>}
      {link
        ? <button disabled={working} onClick={() => void end()} className={secondary}>End group order</button>
        : (
          <div className="flex flex-wrap gap-x-4">
            <button disabled={working} onClick={() => void start()} className={secondary}>Invite by link</button>
            <button disabled={busy} onClick={() => onSay("Remove the group, it's just for me")} className={secondary}>Order just for me</button>
          </div>
        )}
    </section>
  );
}
