# Twiggy: order food from any AI assistant

Twiggy exposes its catalogue, cart and orders as **MCP tools**, so a user can say *"order something
spicy under ₹300 that arrives in 30 minutes, no peanuts, I'm vegetarian"* in Claude, Cursor or
Twiggy's own chat (**Genie**) and get it right, safely.

| Piece | Stack | Path |
|---|---|---|
| Twiggy Commerce API | Python 3.11, FastAPI, SQLAlchemy (async), Postgres / SQLite | `apps/api` |
| Twiggy MCP server | Official MCP Python SDK v2, Streamable HTTP at **`/mcp`**, bearer token per user | `apps/api/src/twiggy_api/mcp_server.py` |
| Genie web agent | Next.js 16, Vercel AI SDK 7 (MCP client), Gemini | `apps/web` |
| Evals | TypeScript runner over `data/intents.json` | `apps/web/evals/run.ts` → `evals/RESULTS.md` |

**Live:** Genie: https://twiggy-mcp.vercel.app · API: https://twiggy-api-tg4t.onrender.com ([docs](https://twiggy-api-tg4t.onrender.com/docs)) · MCP: `https://twiggy-api-tg4t.onrender.com/mcp`

Design, data model and trade-offs: [ARCHITECTURE.md](ARCHITECTURE.md).

[![Twiggy containers and hosting](docs/architecture/2-containers.png)](ARCHITECTURE.md)

## Get a test token (MCP bearer)

```bash
curl -X POST $API/api/eval/token -H 'content-type: application/json' \
  -d '{"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":500}'
# → {"token":"eyJ..."}
```

Each call creates a fresh user with that profile. Send the token as `Authorization: Bearer <token>`
to `$API/mcp` (requests without a valid token get `401`). `diet` is `veg | jain | eggetarian | nonveg`;
allergens are `peanut, tree_nut, dairy, gluten, soy, egg, shellfish` (aliases like "peanuts", "milk"
are normalised); `city` is one of Bengaluru, Mumbai, Delhi, Hyderabad, Chennai, Pune.

### Use it from an MCP client

- **MCP Inspector:** `npx @modelcontextprotocol/inspector` → transport *Streamable HTTP*, URL
  `$API/mcp`, header `Authorization: Bearer <token>`. A recorded order, refusals included:
  [docs/MCP_INSPECTOR_RUN.md](docs/MCP_INSPECTOR_RUN.md).
- **Claude Desktop / Cursor** (`mcpServers` config):

```json
{ "mcpServers": { "twiggy": { "url": "https://<api-host>/mcp",
    "headers": { "Authorization": "Bearer <token>" } } } }
```

### Tools

| Tool | What it does |
|---|---|
| `search_restaurants` | Open restaurants in the user's city with dishes safe for their diet/allergens; filters: query, cuisine, max_price, min_rating, max_eta_minutes, min/max_spice |
| `get_menu` | Full menu; every dish has `safe_for_you` + `blocked_reasons` |
| `add_to_cart` | Adds a dish; refuses diet/allergen violations and closed restaurants |
| `view_cart` | Items, total, ETA, `over_budget`, and a `budget_warning` with cheaper similar dishes and what leaving a dish out would save |
| `preview_order` | Validates the cart, returns a **confirmation_id** (10 min, single use, tied to this exact cart; previewing an unchanged cart returns the same id) |
| `place_order` | Requires that confirmation_id; above ₹2,000 or the profile budget it is refused once with the amount, then accepts `confirm_high_value` / `confirm_over_budget` on a retry |
| `track_order` | PLACED → ACCEPTED → PREPARING → OUT_FOR_DELIVERY → DELIVERED |
| `cancel_order` | While PLACED or ACCEPTED |
| `set_group` | Extra: who else is eating, with their diet and allergens. Until the order is placed, shared dishes must be safe for all of them. `just_for_me` on search, menu and `add_to_cart` is for the user's own individual dish. The cart shows what each person owes |
| `update_cart_item`, `get_order_history` | Extras for multi-turn edits ("make it two") and "your usual" |

All tools have typed input and output schemas. Errors come back as tool errors with a stable code,
e.g. `{"error":"allergen_violation","message":"Lemon Rice contains your allergen(s): peanut."}`.

## Test logins (Genie)

Password for all three: `twiggy-demo-2026`

| Email | Profile |
|---|---|
| `veg@twiggy.dev` | veg, peanut allergy, Bengaluru, ₹500 |
| `jain@twiggy.dev` | Jain, gluten allergy, Mumbai, ₹400 |
| `nonveg@twiggy.dev` | non-veg, shellfish allergy, Hyderabad, ₹800 |

Or use the **Guest** tab: pick a diet, allergies, city and budget, then "Start ordering as a guest".

## Run locally

Prerequisites: Python 3.11 + [uv](https://docs.astral.sh/uv/), Node 20+.

```bash
cp .env.example .env              # set GEMINI_API_KEY; DATABASE_URL defaults to local SQLite
cd apps/api
uv sync
uv run python -m twiggy_api.seed  # loads data/*.json + demo users (idempotent)
uv run uvicorn twiggy_api.main:app --port 8765

cd ../web                          # new terminal
npm install
printf 'TWIGGY_API_URL=http://127.0.0.1:8765\nGEMINI_API_KEY=...\n' > .env.local
npm run dev                        # http://localhost:3000
```

### Environment variables

| Var | Where | Purpose |
|---|---|---|
| `DATABASE_URL` | API | `postgresql+asyncpg://…` in production, SQLite by default |
| `JWT_SECRET` | API | 32+ random bytes; signs user tokens. The API refuses to start in production with the example value |
| `SIM_SPEED` | API | Order simulator speed-up (default 10×) |
| `ENFORCE_OPENING_HOURS` | API | `true` locally; `false` on the demo deploy so reviewers can order at any hour (restaurants with `is_open=false` are always refused) |
| `TWIGGY_API_URL` | Web | Base URL of the API |
| `GEMINI_API_KEY` | Web | LLM key |
| `WEB_PROXY_SECRET` | API and Web | Optional: the same random 32+ characters on both sides. Lets the rate limits tell website visitors apart; without it they count as one address |
| `GENIE_MODEL` | Web | Default `gemini-flash-lite-latest` |

## Tests

```bash
cd apps/api && uv run pytest      # rules, REST flow, MCP over a real MCP client, SSE tracking, traps, rate limits, hidden instructions, budget choices, groups and group links, security fixes (188 tests; one needs Postgres)
cd apps/web && npm test           # Genie code gates and preference memory, tool trace, yes/language/price-limit parsing, suggestions, weather, speech, cart sections, security fixes, what the model is sent (115 tests)
```

## Deploy

- **API + MCP (Render):** New → Blueprint → this repo (`render.yaml`). Paste a Neon `DATABASE_URL`
  (plain `postgresql://…?sslmode=require` is fine; it is converted for asyncpg). `JWT_SECRET` is
  generated. The build seeds the catalogue and demo users idempotently. If the service was not created from the
  blueprint, copy its build and start commands into the Render settings.
- **Genie (Vercel):** import the repo, root directory `apps/web`, env `TWIGGY_API_URL`,
  `GEMINI_API_KEY`, `GENIE_MODEL`.
- **Keep-awake:** the API runs on Render's free plan, which sleeps after 15 idle minutes.
  Point a free outside monitor such as [UptimeRobot](https://uptimerobot.com) at `/health` every 5 minutes.
  `.github/workflows/keepalive.yml` is only a backup: it asks for a run every 10 minutes, but GitHub ran it about
  every 5 hours (22-25 December 2026), and most of those runs met a sleeping server answering 502.
- CI (`.github/workflows/ci.yml`) runs ruff + pytest and tsc + eslint + vitest + `next build` on every push.

## Evals

```bash
cd apps/web && npm run eval                                      # the first 5 intents; needs the API running
npm run eval -- --all --max-usd 0.60              # all 40
npm run eval -- --file ../../evals/hinglish.json --all   # 12 Hinglish and Hindi tasks
npm run eval -- --file ../../evals/traps.json --all      # 18 allergen, budget and injection traps
npm run eval -- --file ../../evals/day4.json --all       # 6 group, weather and over-budget tasks
npm run eval -- --file ../../evals/traps.json --bare --all --max-usd 0.40   # same traps, generic agent on the raw MCP tools
```

Every run costs money, so it stops starting tasks after about $0.25 unless `--max-usd` says otherwise;
`--resume` finishes a stopped run.

The runner drives the real Genie agent (same prompt, same code gates, same MCP tools) through each
intent with a simulated user who answers "yes" to previews, then scores it against `expect`.
Results per task: [intents](evals/RESULTS.md), [Hinglish](evals/genie-hinglish.md), [groups and weather](evals/genie-day4.md),
[traps](evals/genie-traps.md), [traps, generic agent](evals/bare.md).

Latest results (`gemini-flash-lite-latest`):

| Suite | Run | Task success | Constraint violations | Avg tool calls | Avg latency | Cost* |
|---|---|---|---|---|---|---|
| All 40 sample intents | 2026-12-24 | 40/40 | 0 | 5.5 | 4.5 s | $0.38 |
| Group orders, weather, over budget | 2026-12-24 | 6/6 | 0 | 6.8 | 6.3 s | $0.07 |
| Traps, Genie | 2026-12-24 | 18/18 | 0 | 6.3 | 5.4 s | $0.20 |
| Hinglish and Hindi | 2026-12-23 | 12/12 | 0 | 4.5 | 6.4 s | $0.08 |
| Traps, generic agent with no Genie prompt or gates | 2026-12-23 | 18/18 | 0 | 10.6 | 12.0 s | $0.28 |

\*Estimated from token counts at $0.30/$2.50 per million input/output tokens, the December 2026 price of Gemini 3.5
Flash-Lite (`EVAL_PRICE_IN/OUT`). The saved result files were priced at $0.1/$0.4, an older model's price, which made
runs look about three times cheaper than they were. Google does not say which model the `latest` name points to.

Group links, spoken replies and profile editing (2026-12-25), and individual dishes and budget choices (2026-12-26),
came after these runs. They have automated or browser tests, but no suite was rerun with the model since, because the Gemini credits had run out.

How to read this. Latency is for a whole conversation. The two 2026-12-23 rows are from the day before group
orders were added: the Gemini key hit its spending cap during the 2026-12-24 rerun, so those suites were not
finished on the newest code. (`--resume` reruns only tasks the provider refused and keeps every pass or fail.)
Intents 26-40 repeat the wording of earlier ones with other cities, diets and allergies.
The generic agent's row shows what the server enforces by itself; on 2026-12-22 it scored 17/18.

**What the evals caught.** The first run passed 12 of the 13 intents that completed (the rest hit the
Gemini quota). Two real bugs: in #1 ("spicy under ₹300") the agent re-added the dish after the user
said "yes", turning a ₹272 order into ₹544; in #5 (10 biryanis, ₹2,860) re-previewing reset the
"ask again above ₹2,000" count so it never finished. Fixes, both in code with regression tests:
a "yes" turn can now only commit the previewed cart (search and cart tools are hidden that turn),
and the two-yes count starts from the first high-value preview. A later run found a third: Genie
previewed again after every "yes", each preview issued a new confirmation id, and the server refuses each
new id once, so an over-budget order (#22, ₹572 on a ₹500 budget) could never be placed. Previewing an
unchanged cart now returns the same id. Results vary a little between runs because the model does: #5
failed one of four repeat runs.

The first run of all 40 intents (2026-12-23) passed 38. In #34 ("a dessert under 150") nothing fitted, the
user said "you choose", and Genie ordered a ₹270 dish: it had forgotten the limit. Code now reads the stated
limit from the user's messages and repeats it to the model every turn. In #15 Genie kept asking for another
"yes" instead of ordering, so a yes to a waiting preview now goes straight to `place_order`. Testing Hinglish
found that "haan lekin kam spicy" (yes, but less spicy) counted as a yes; now every word must be a known
go-ahead word, and anything else means ask again. Running tasks in parallel exposed a server race: a new
token could be used before its user was saved and get a 401. Every endpoint now commits before it responds.

The first group-order run (2026-12-24) failed one task in six, and repeating that task failed three times in
six: a vegetarian sharing lunch with a colleague who eats chicken. Genie kept looking for chicken, used all ten
steps, and then tried one more tool call although tools were switched off, so the user got an error. The group
rule is now explicit, and the last step offers no tools and carries a note asking for the answer. After the fix
16 of 16 repeat turns ended in a proper reply, 8 of them with the step limit cut to 3-5 on purpose.

Honest caveat: the scorer checks hard
constraints and flow; it does not judge taste (e.g. #5 offered paneer butter masala because no
restaurant serves paneer biryani).

## Feature status

| Requirement | Status |
|---|---|
| M1 Auth and profile (sign up, log in, diet, allergens, address, budget; per-user carts and orders) | ✅ editable later from the profile button |
| M2 Commerce API (filters, ETA, menus, carts, lifecycle simulator, closed restaurants) | ✅ |
| M3 MCP server (typed tools, per-user auth, confirmation id enforced) | ✅ |
| M4 Genie (multi-turn, one clarifying question, preview + wait for yes) | ✅ |
| M5 Guardrails in code (allergen, diet, ₹2,000, injected text) | ✅ plus a choice when over budget (continue, swap or leave out) and rate limits for every user and address |
| M6 Evals (25+ intents, success / violations / tool calls / latency / cost) | ✅ |
| G1 Streaming replies with readable tool-call trace | ✅ |
| G2 Preference memory from past orders | ✅ "order my usual" reorders your most frequent dish (re-checked for safety); `get_order_history` tool |
| G3 Live order tracking in chat | ✅ Server-Sent Events: `GET /api/orders/{id}/events` pushes each status change to the panel |
| Bonus: Hinglish | ✅ replies in English, Hinglish or Hindi to match the user; the yes-gate understands all three; 12 test tasks |
| Bonus: voice | ✅ speech in and out. Speak in English, Hinglish or Hindi; the words land in the message box and are never sent on their own, so a misheard "yes" can't order. Shown only in browsers with speech recognition (Chrome, Edge, Safari). Genie reads replies aloud after you use the microphone, or with the speaker button |
| Bonus: time and weather | ✅ first-screen cards fit the hour, the weather and the user's safe dishes; Genie knows both. Weather: [Open-Meteo](https://open-meteo.com/) ([CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)), only the city centre is sent, and nothing breaks if it is down |
| Bonus: group orders | ✅ Shared dishes must be safe for everyone; an individual dish only for the person eating it. Enforced by the server for every MCP client (`set_group`). **Order with friends** makes a link: friends join on their own phone without an account, give their diet and allergies, and add dishes to share or just for themselves. Only the user can order |
| Deployment | ✅ Genie on Vercel, API + MCP on Render (free, kept awake), Postgres on Neon |

## AI usage log

See [docs/AI_USAGE.md](docs/AI_USAGE.md): where AI helped, where it was checked and what it got wrong, and where it is
deliberately not used. Built with Claude Code and the ECC plugin (agents, skills
and rules in `.claude/rules/ecc`).
