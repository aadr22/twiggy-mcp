/**
 * Did this request come from our own pages? Another site can make a visitor's browser send requests here, for
 * example to log them in to someone else's account. A page can't change these headers. Tools that aren't
 * browsers send neither, and have no visitor's cookies to misuse.
 */
export function sameOrigin(req: Request): boolean {
  const site = req.headers.get("sec-fetch-site");
  if (site) return site === "same-origin" || site === "none";
  const origin = req.headers.get("origin");
  if (!origin) return true;
  return URL.canParse(origin) && new URL(origin).host === (req.headers.get("x-forwarded-host") ?? req.headers.get("host"));
}

export const forbidden = () => Response.json({ message: "Open Twiggy and try again from there." }, { status: 403 });
