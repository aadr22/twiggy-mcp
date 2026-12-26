import type { Metadata } from "next";
import { Suspense } from "react";
import JoinGroup from "@/components/JoinGroup";

export const metadata: Metadata = { title: "Join a Twiggy group order", robots: { index: false } };

async function Group({ params }: { params: Promise<{ token: string }> }) {
  return <JoinGroup token={(await params).token} />;
}

export default function JoinPage({ params }: PageProps<"/join/[token]">) {
  return (
    <Suspense fallback={<p role="status" className="grid min-h-dvh place-items-center text-muted">Opening the group order…</p>}>
      <Group params={params} />
    </Suspense>
  );
}
