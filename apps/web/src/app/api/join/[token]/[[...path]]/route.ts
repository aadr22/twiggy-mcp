import { cookies } from "next/headers";
import { backend } from "@/lib/backend";
import { forbidden, sameOrigin } from "@/lib/sameOrigin";

const COOKIE = "twiggy_guest";
const LINK_HOURS = 3;
type Ctx = { params: Promise<{ token: string; path?: string[] }> };

/**
 * A friend's calls for one group order. Their key stays in an httpOnly cookie limited to this link's path,
 * so it is separate from a Twiggy login in the same browser and from other group orders.
 */
async function forward(req: Request, ctx: Ctx) {
  if (req.method !== "GET" && !sameOrigin(req)) return forbidden();
  const { token, path = [] } = await ctx.params;
  const jar = await cookies();
  const key = jar.get(COOKIE)?.value;
  const target = ["/api/join", token, ...path].map((p, i) => (i ? encodeURIComponent(p) : p)).join("/");
  const res = await backend(target + new URL(req.url).search, {
    method: req.method,
    body: req.method === "GET" ? undefined : await req.text(),
    headers: key ? { "x-guest-key": key } : {},
  }).catch(() => null);
  const data = await res?.json().catch(() => null);
  if (!res || !data) return Response.json({ message: "Twiggy is waking up. This can take a minute." }, { status: 503 });
  if (!res.ok || path.length > 0 || req.method === "GET") return Response.json(data, { status: res.status });
  jar.set(COOKIE, (data as { key: string }).key, {
    httpOnly: true, sameSite: "lax", secure: process.env.NODE_ENV === "production",
    maxAge: LINK_HOURS * 60 * 60, path: `/api/join/${token}`,
  });
  return Response.json({ ok: true });
}

export { forward as GET, forward as POST };
