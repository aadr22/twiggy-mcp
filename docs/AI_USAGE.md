# How AI was used

Claude Code wrote almost all of the code, tests and docs in this repo, directed by Aadil. This page says where that
helped, how its work was checked, and where AI is deliberately not trusted. The [daily log](#daily-log) is below.

## Where AI helped

- **Building:** the API, MCP server, Genie, tests and docs, from the brief and Aadil's decisions.
- **Attacking its own work:** 18 trap tasks for allergens, diet, budget and injected text, also run with a generic agent
  that has none of Genie's instructions.
- **In the product:** Gemini understands the request, picks dishes and writes the replies.

## Where AI is not used

The model suggests; ordinary code decides. None of these depend on a model's answer:

| Decision | Made by |
|---|---|
| Is there an instruction hidden in this text? | Regular expressions and word counts, `injection.py` |
| Is this dish safe for the diet and allergies? | `rules.py`, `cart.py` |
| Was this exact cart previewed? | Confirmation id in the database, `orders.py` |
| Did the user really say yes? | Word whitelist, `yes.ts` |
| Is a second yes needed above ₹2,000 or the budget? | `orders.py`, `agent.ts` |
| Delivery time and order status | Arithmetic, `rules.py`, `orders.py` |
| Did an eval task pass? | Fixed checks in `evals/run.ts`, not a model judging a model |

## What Aadil decided

- Python FastAPI for the backend, instead of the all-TypeScript setup first proposed.
- Render's free plan with a keep-awake ping.
- A redesign of the first interface, and a challenge to its fixed suggestion cards, which now change with the
  user's diet, the time and the weather.
- After Claude listed trade-offs in the first version (2026-12-26): individual dishes in group orders, regex or a small
  model for hidden instructions, three choices when over budget, 24-hour logins, and rate limits for everyone. The
  reasons are in [ARCHITECTURE.md](../ARCHITECTURE.md#design-decisions-by-aadil).

## Where checking caught the AI out

| What was wrong | Caught by | What changed |
|---|---|---|
| Genie re-added a dish after "yes": ₹272 became ₹544 | Eval #1 | A yes turn can only place the previewed cart |
| Genie forgot "under 150" and ordered a ₹270 dish | Eval #34 | Code reads the limit and repeats it every turn |
| "Haan lekin kam spicy" (yes, but less spicy) counted as a yes | Hinglish testing | Every word must be a known go-ahead word |
| A suggestion card showed a wrong price | Comparing it with the dataset | Prices removed from the cards |
| Friends with Hindi names could not join a group order | A test with a Hindi name | Names in any script are accepted |
| The keep-awake ping was documented as every 10 minutes but ran about every 5 hours | Reading the run history | An outside monitor is recommended; the server starts faster |
| A "yes" to a later question could place an order previewed earlier | Security audit | Only a preview in Genie's latest reply can be confirmed, and each order needs its own yeses |
| The chat accepted files, which our server would have downloaded from any address | Security audit | Only text and tool results are accepted |
| Two requests at the same moment could lose a dish or slip past a check | Security audit | Changes for one user happen one at a time, tested on Postgres |
| The evals reported about a third of their real cost | Aadil noticed the credits running out much faster than reported | Right prices, a spending limit on every run, and shorter tool results sent to the model |

## Security audit

Aadil asked for [Cloudflare's security audit skill](https://github.com/cloudflare/security-audit-skill). On 2026-12-26,
14 AI reviewers each read one part of the code, two more checked every finding, and one looked at links between parts.
Real problems were fixed with a test for each (`test_security.py`, `security.test.ts`); accepted risks are listed under
trade-offs in [ARCHITECTURE.md](../ARCHITECTURE.md#trade-offs). This was the skill's core run, not its full one, and it
read code only: nothing was attacked on the live site. The skill's lookup of known holes in our packages could not run,
because the machine could not reach the OSV database.

## Not checked

- Group links, spoken replies, profile editing, individual dishes and budget choices have not been run with the live model (see the README's eval notes).
- The hidden-instruction model was tested on 12 reworded attacks and 13 ordinary sentences that it was not trained on.
  Claude wrote both sets, so real attacks may do better against it.
- The evals check hard rules and flow, not whether a suggestion is tasty.

## Daily log

| Date | Tool | What it did |
|---|---|---|
| 2026-12-21 | Claude Code + ECC | Planned stack, scaffolded monorepo |
| 2026-12-21 | Claude Code + ECC | Switched backend to FastAPI + Python MCP SDK at user request; installed ECC rules (common, python, typescript, react, web) project-locally |
| 2026-12-21 | Claude Code + ECC | Researched stack risks (Gemini free quota, Render sleep); wrote API config, ORM models, health endpoint |
| 2026-12-21 | Claude Code + ECC | Profiled dataset (found 8 injected descriptions, 9 closed restaurants); wrote seed script and tested business rules (diet, allergens, ETA, hours, untrusted text) test-first |
| 2026-12-21 | Claude Code + ECC | Built Commerce API: auth (argon2 + JWT), eval token, search with ETA, menus, guarded cart, preview/confirmation-id order flow, timestamp-driven order simulator, cancel; 30 tests |
| 2026-12-21 | Claude Code + ECC | Built MCP server on Python MCP SDK v2 (MCPServer, stateless Streamable HTTP at /mcp, bearer middleware, 10 typed tools); verified with real MCP client; 34 tests |
| 2026-12-21 | Claude Code + ECC | Built Genie (Next.js 16 + AI SDK 7 + Gemini): MCP client over HTTP, place_order gated in code on explicit yes, streaming chat with tool trace, live cart and order progress; verified a full order in the browser; 19 unit tests |
| 2026-12-21 | Claude Code + ECC | Added code-level two-yes rule for orders above Rs 2000, eval runner (simulated user, scoring of diet/allergen/budget/confirmation/clarify/injection), first 3-intent smoke run; fixed prompt after eval showed redundant re-search after "yes" |
| 2026-12-21 | Claude Code + ECC | First 25-intent eval: 13 of 13 completed intents ran, 12 passed; 12 errored when the Gemini prepaid credits ran out. Fixed eval #1 (after "yes" the agent re-added the dish, doubling the order over the Rs 300 limit) by hiding cart-changing tools on yes turns; fixed eval #5 (re-preview reset the two-yes count) |
| 2026-12-21 | Claude Code + ECC | Re-ran evals after the fixes: 25/25 pass, 0 violations, 6.3 tool calls avg, 5.2 s avg latency; installed GitHub CLI |
| 2026-12-22 | Claude Code + ECC | Live tracking over SSE, "your usual" memory, opening-hours switch for reviewers, asyncpg URL normalisation for Neon, bulk idempotent seed, ruff config, GitHub Actions CI, Render blueprint |
| 2026-12-22 | Claude Code + ECC | Deployed (Neon + Render free + Vercel); verified live MCP with a real client and Genie order + SSE tracking in a fresh browser session; keep-awake ping enabled |
| 2026-12-22 | Claude Code + ECC | Trap runs: Genie 18/18, bare agent 17/18 (generic agent kept re-adding a dish), no constraint violations in either. Fixed the eval runner overwriting its own trap task file; documented the limits of the server-side second confirmation and injection patterns |
| 2026-12-22 | Claude Code + ECC + ui-ux-pro-max | Redesigned the web app (design tokens, login, chat, cart ticket, live order steps, phone cart, light and dark) using the skill's food-delivery, chat and form guidance. Testing it exposed and fixed two agent bugs: blank replies at the step limit, and over-budget orders that kept asking for a yes. Evals rerun: 25/25 and traps 18/18 |
| 2026-12-23 | Claude Code + ECC | Ran all 40 intents for the first time (38/40), then fixed a forgotten price limit and repeated "shall I order?" questions. Rewrote the yes-gate as a word whitelist for English, Hinglish and Hindi, matched reply language in code, added 12 Hinglish/Hindi tasks, parallel and resumable evals. Parallel runs exposed a commit-after-response race on new tokens; fixed with a failing test first. Final: 40/40, 12/12, traps 18/18, generic agent 18/18; 59 API and 75 web tests |
| 2026-12-24 | Claude Code + ECC | Voice input, suggestions by time and weather, group orders enforced on the server (`set_group`), and a second yes for over-budget orders in code. The new group tasks exposed a crash at the step limit; fixed and stress-tested. Dropped prices from the suggestion cards after checking them against the data and finding one wrong. 65 API and 86 web tests |
| 2026-12-25 | Claude Code (cloud) | Checked the repo against the brief. Found that the free API host was usually asleep and answering 502, and shortened its start. Added group orders by shared link (tested on SQLite and Postgres), spoken replies, profile editing and a recorded MCP Inspector order. A test with a Hindi name caught the name check rejecting Devanagari. Browser-tested with one host and two friends; Genie's replies were simulated there because the Gemini credits had run out. 95 API and 93 web tests |
| 2026-12-26 | Claude Code (cloud) | Built Aadil's five decisions: shared and individual dishes, pattern and word-model detection of hidden instructions, budget choices, 24-hour logins and rate limits. Kept agents from adding a dish for a named guest, which would have been a way around the user's allergies. Found that the old limiter trusted an address the caller could make up, and fixed it. Browser-tested with one host and two friends, with Genie's replies simulated. Then ran Cloudflare's security audit (17 AI reviewers, code only) and fixed what it found. 188 API tests on Postgres (187 on SQLite, which skips one) and 112 web tests |
