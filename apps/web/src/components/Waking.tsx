"use client";

import { useRouter } from "next/navigation";
import { useEffect } from "react";
import Brand from "./Brand";

const RETRY_MS = 5000;

/** Shown while the API's free host wakes up; checks again by itself until it answers. */
export default function Waking() {
  const router = useRouter();
  useEffect(() => {
    const timer = setInterval(() => router.refresh(), RETRY_MS);
    return () => clearInterval(timer);
  }, [router]);
  return (
    <main className="grid min-h-dvh place-items-center p-6 text-center">
      <div role="status">
        <Brand className="text-2xl" />
        <p className="mt-4 text-lg font-semibold">The kitchen is waking up…</p>
        <p className="mt-1 text-muted">This can take a minute. The page continues by itself.</p>
      </div>
    </main>
  );
}
