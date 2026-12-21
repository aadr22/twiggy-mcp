import { backend, getToken } from "@/lib/backend";

/** Forwards browser calls to the Commerce API with the user's token from the httpOnly cookie. */
async function forward(req: Request, ctx: { params: Promise<{ path: string[] }> }) {
  const token = await getToken();
  if (!token) return Response.json({ error: "unauthorized" }, { status: 401 });
  const { path } = await ctx.params;
  const url = new URL(req.url);
  const body = req.method === "GET" ? undefined : await req.text();
  const res = await backend(`/api/${path.join("/")}${url.search}`, { method: req.method, body }, token);
  return new Response(res.body, { status: res.status, headers: { "content-type": "application/json" } });
}

export { forward as GET, forward as POST, forward as PUT };
