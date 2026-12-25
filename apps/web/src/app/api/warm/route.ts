import { connection } from "next/server";
import { backend } from "@/lib/backend";

/** Called when the login page opens, so a sleeping API starts waking before the user submits the form. */
export async function GET() {
  await connection();
  const res = await backend("/health").catch(() => null);
  return Response.json({ awake: res?.ok ?? false });
}
