import { cookies } from "next/headers";
import { backend, TOKEN_COOKIE } from "@/lib/backend";
import { forbidden, sameOrigin } from "@/lib/sameOrigin";

const DAY = 60 * 60 * 24; // the token itself lasts as long

/** POST {mode: "login"|"signup"|"demo", ...} -> sets an httpOnly token cookie. */
export async function POST(req: Request) {
  if (!sameOrigin(req)) return forbidden();
  const body = await req.json().catch(() => null);
  const { mode, ...rest } = body ?? {};
  const path =
    mode === "signup" ? "/api/auth/signup" : mode === "demo" ? "/api/eval/token" : "/api/auth/login";
  const res = await backend(path, { method: "POST", body: JSON.stringify(rest) }).catch(() => null);
  if (!res) return Response.json({ message: "Twiggy is unreachable right now. Please retry." }, { status: 502 });
  const data = await res.json().catch(() => null);
  if (!data) return Response.json({ message: "Twiggy is waking up. Please try again in a minute." }, { status: 503 });
  if (!res.ok) return Response.json(data, { status: res.status });
  (await cookies()).set(TOKEN_COOKIE, data.token, {
    httpOnly: true,
    sameSite: "lax",
    secure: process.env.NODE_ENV === "production",
    maxAge: DAY,
    path: "/",
  });
  return Response.json({ ok: true });
}

export async function DELETE(req: Request) {
  if (!sameOrigin(req)) return forbidden();
  (await cookies()).delete(TOKEN_COOKIE);
  return Response.json({ ok: true });
}
