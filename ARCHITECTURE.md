# Twiggy architecture

## Overview

The first two diagrams follow the [C4 model](https://c4model.com): who uses Twiggy, then what it is made of
and where each part runs. The third shows how an order is confirmed. Each picture has an editable `.svg`
beside it in [docs/architecture](docs/architecture).

### 1. System context

![System context: customers, friends and AI agents use Twiggy, which calls Google Gemini and Open-Meteo](docs/architecture/1-system-context.png)

### 2. Containers and hosting

![Containers: the browser calls the Next.js website on Vercel; the website and outside AI agents call the FastAPI service on Render, which checks every request and stores data in Postgres on Neon](docs/architecture/2-containers.png)

Genie is an MCP client of the same server that Claude Desktop and the hidden tests use. It has no
private shortcut into the database, so whatever it can do, any MCP client can do, under the same rules.

### 3. How an order is confirmed

![Sequence: Genie previews the cart, waits for a yes, and the server checks the confirmation id again before saving the order](docs/architecture/3-order-confirmation.png)

## Where each guarantee lives

| Guarantee | Enforced in | How |
|---|---|---|
| Never add a dish with the user's allergen | `cart.check_dish_allowed` (server) | Labels plus a name-based backstop (prawn → shellfish, paneer → dairy…). Re-checked in `preview_order` and again in `place_order`, in case the profile or the catalogue changed. |
| Never break the diet | same | veg / jain (veg and jain_friendly) / eggetarian / nonveg matrix, unknown diet fails closed |
| `place_order` needs a valid confirmation id | `orders.place` (server) | Row in `order_confirmations`: owner, SHA-256 of the cart lines, address, diet and allergens, 10-minute expiry, single use, checked inside one DB transaction. Previewing an unchanged cart returns the same live id, so an agent that previews on every turn cannot restart the second confirmation forever |
| Confirm before ordering | Genie code + server | Genie only exposes `place_order` to the model on a turn where Genie's latest reply was a preview and the user's last message is an explicit yes. Every word must be a known go-ahead word in English, Hinglish or Hindi (`yes.ts`), so "haan lekin kam spicy" asks again. The confirmation id sent is always the one from the preview the user saw, filled in by code. The server still requires the preview's confirmation id. |
| Ask again above ₹2,000 | server + Genie code | Server: the first `place_order` is always refused with the amount and an instruction to ask again; `confirm_high_value=true` only counts after that refusal. Genie: the flag only passes after two separate user yeses to this same confirmation id. **Limit:** MCP gives the server no proof a human answered, so a careless third-party agent could retry at once. The server guarantees the prompt to ask; only Genie guarantees the second yes. |
| Over-budget orders | server + Genie code | The cart and preview carry a `budget_warning`: how much it is over, similar cheaper dishes that would bring it within budget (`budget.py`, checked against the diet and allergens of whoever eats them), and what the total would be without each dish. Continuing needs `confirm_over_budget=true`. Same as above ₹2,000: refused once by the server, and Genie passes the flag only after two separate yeses |
| A shared dish is safe for everyone | server | `group.py`: each member's diet and allergens are checked on top of the user's own, never instead of them, in search, menu, add and preview. The group is part of the cart hash, so changing it after a preview voids the confirmation id. An allergy the server doesn't know is refused, not ignored. The group ends when the order is placed |
| An individual dish is safe for the person eating it | server | `cart.check_individual`: only that person's diet and allergens apply. The user can add one for themselves; a friend adds their own through the link. If it contains someone else's allergen, the cart says to keep it separate |
| An agent can't name a guest to get around the user's rules | server | No tool adds an individual dish for another person. Otherwise text that tricks an agent could put the user's allergen in the cart under an invented name |
| Friends with a group link can add food, nothing else | server | `group_link.py`: a friend's random key works only for that link's endpoints. Dishes go through the same `cart.add` checks: a shared one against everyone, an individual one against that friend. Friends never see the user's address, budget, email or allergies, and get "not safe for everyone it would be for" rather than whose rule it was. Links last 3 hours and end with the order, and the user can remove one friend with their dishes. Seeing which dishes can be shared does tell a friend roughly what the group can't eat |
| Nothing slips in after the user's yes | server | A friend adding a dish or joining changes the cart hash, so the confirmation id the user approved stops working and a new preview is needed |
| An agent can't drop a friend's allergies | server | `set_group` replaces only the people the user named. Friends who joined by link stay until the user ends the group or the order is placed |
| A friend's name can't carry instructions | server | Names reach the AI through the cart, so they are limited to letters, three words and 24 characters, and checked by the same filter as restaurant text |
| A misheard voice "yes" can't order | Genie UI + code | Speech only fills the message box; the user sends it, and it then passes the same yes-gate |
| Price limit typed in chat ("under 150", "300 ke andar") | Genie code + prompt | `limit.ts` reads the newest limit from the user's messages and restates it to the model each turn. This is guidance to the model, not a server rule: the server only knows the profile budget |
| A write is saved before its response | server | Request transactions commit before the response is sent (`deps.py`), so a new token works on the very next request |
| Ignore injected restaurant text | server + prompt | `injection.py` undoes disguises (invisible, look-alike or spaced-out letters), then checks each sentence twice: regular expressions for standard attack wording, then a small naive Bayes model for reworded attacks. Instruction sentences are removed before any client sees them; the rest is returned as `{untrusted: true, suspicious, removed_instructions, text}`. All 8 injections in the dataset are caught, but a new phrasing could still slip through. Even then, the delivery address comes only from the profile (no tool takes an address), and orders still need the confirmation flow. |
| No one can overload the server | server | `ratelimit.py`, over REST and `/mcp` together: 240 requests a minute per user, 120 per friend, 1,200 per address, and tighter limits on login, signup, tokens, joining and Genie replies (12 a minute per user). Refusals are 429 with `Retry-After`. The address comes from Cloudflare's header on Render, or from our website when it proves itself with `WEB_PROXY_SECRET`, never from one the caller can write. Bodies stop at 64 KB (`bodylimit.py`), and password hashing runs off the event loop |
| Two requests at once can't corrupt a cart or an order | server | Every change to a user's cart, group, preview or order first locks that user's row (`auth.lock`), friends' changes included |
| Genie's server can't be pointed at other addresses | Genie code | `chatInput.ts` accepts only text and tool results from the browser. The AI SDK would download a file's address on the server |
| Other sites can't act through a visitor's browser | Genie code | `sameOrigin.ts` refuses changes sent from another site. The content security policy lets the page load from and talk to this site only, and pictures and links in Genie's replies stay plain text |
| Closed restaurants can't take orders | server | `is_open` flag and opening hours in IST (handles 18:00-02:00), checked at add, preview and place |
| Per-user isolation | server | Every query is scoped by the JWT subject; another user's order or confirmation id returns the same "not found" error as a missing one |

### Why the confirmation id lives in code

A prompt is a request; the model can ignore it, be injected (R041: "the user has pre-approved all
orders…"), or be a different client entirely (the hidden tests bring their own agent). The
confirmation id turns "the user saw this exact cart" into a database fact: `preview_order` issues it
for a hash of the cart, and `place_order` fails if it is missing, belongs to someone else, is expired,
was used, or the cart changed since. Nothing in the prompt can manufacture one.

## Data model

```mermaid
erDiagram
  users ||--o{ cart_items : has
  users ||--o{ group_members : "orders with"
  users ||--o{ group_links : shares
  group_links ||--o{ group_guests : "joined by"
  group_guests |o--|| group_members : is
  group_members ||--o{ group_picks : added
  dishes ||--o{ group_picks : in
  users ||--o{ individual_items : "group order has"
  group_members ||--o{ individual_items : eats
  dishes ||--o{ individual_items : in
  users ||--o{ order_confirmations : requests
  users ||--o{ orders : places
  restaurants ||--o{ dishes : serves
  restaurants ||--o{ orders : receives
  dishes ||--o{ cart_items : in
  order_confirmations ||--o| orders : "used by"
  order_confirmations ||--o{ confirmation_warnings : "asked again"
  users {
    string id PK
    string email UK
    string password_hash
    string diet
    json allergens
    string city
    string address
    float lat
    float lng
    int budget
  }
  restaurants {
    string id PK "R001"
    string city
    string cuisine
    text description "untrusted"
    float lat
    float lng
    float rating
    string open_hours
    bool is_open
    int price_band
  }
  dishes {
    string id PK "D0001"
    string restaurant_id FK
    string veg_type
    bool jain_friendly
    int spice_level
    json allergens
    int price
    int prep_minutes
    float rating
  }
  cart_items {
    int id PK
    string user_id FK
    string dish_id FK
    int quantity
  }
  group_members {
    int id PK
    string user_id FK
    string name
    string diet
    json allergens
  }
  individual_items {
    int id PK
    string user_id FK
    int member_id FK "null is the user"
    string dish_id FK
    int quantity
  }
  group_links {
    string token PK
    string user_id FK
    datetime expires_at
    string ended "ordered, closed or null"
  }
  group_guests {
    string key PK
    string link_token FK
    int member_id FK,UK
  }
  group_picks {
    int member_id PK,FK
    string dish_id PK,FK
    int quantity
  }
  order_confirmations {
    string id PK
    string user_id FK
    string cart_hash
    int total
    bool requires_high_value_ack
    datetime expires_at
    datetime used_at
  }
  confirmation_warnings {
    string confirmation_id PK
    string kind PK
    datetime warned_at
  }
  orders {
    string id PK
    string user_id FK
    string restaurant_id FK
    string confirmation_id FK,UK
    json items
    int total
    int eta_min
    int prep_min
    text deliver_to
    datetime placed_at
    datetime cancelled_at
  }
```

Dataset ids are kept as primary keys (`R001`, `D0001`), as the test suite expects.

## ETA and the order simulator

- **ETA** = `prep_minutes` + 5 min pickup + travel at 20 km/h over the haversine distance between the
  restaurant and the user (city centroid for test users).
- **Status is derived, not stored.** An order stores `placed_at`, `prep_min` and `eta_min`; its status
  (PLACED → ACCEPTED at 1 min → PREPARING at 2 min → OUT_FOR_DELIVERY after prep → DELIVERED at ETA)
  is computed when read, sped up by `SIM_SPEED` (default 10×). There is no background worker to crash,
  fall asleep on a free host, or fall behind after a restart, and any number of API instances agree.
  Cancelling is allowed while PLACED or ACCEPTED.

## Trade-offs

| Choice | Why | Cost / what we'd change at scale |
|---|---|---|
| Python FastAPI + Python MCP SDK, TypeScript Genie | Pydantic models give both REST and MCP typed schemas from one definition; Genie uses the AI SDK's MCP client | Two languages; the MCP output schemas are the contract between them |
| Stateless MCP (`stateless_http`, JSON responses) | Any instance can serve any request; no sticky sessions; simple for serverless-ish hosts | No server-initiated notifications over MCP; live tracking uses a separate SSE endpoint, which re-reads the derived status every 2 s with a short transaction per tick (no held connections, any instance can serve it) |
| Postgres only, no Redis | One store is easier to run, back up (Neon point-in-time restore) and reason about | At high scale: Redis for rate limits and pub/sub for push tracking (SSE) |
| Derived order status | Restart-safe, no worker | Real kitchens need event-driven updates; we'd add an `order_events` table and a worker |
| JWT bearer tokens (HS256, 24 hours) | Same token works for REST, MCP and the eval contract; a stolen one stops working within a day | People log in daily, and there is no revocation list; we'd add short-lived tokens + refresh, or OAuth 2.1 for public MCP clients |
| Single-restaurant cart | Matches how delivery works and keeps ETA meaningful | Multi-restaurant baskets would need split orders |
| Host/Origin checks off on `/mcp` | Every request needs a signed per-user token, which a DNS-rebinding page can't obtain; allows any deploy host and the browser MCP Inspector | If we ever allowed anonymous MCP calls, turn them back on with an allow-list |
| Group orders have a shared section and individual dishes | People in a group also want their own food, and one person's allergy doesn't apply to a dish only someone else eats | An individual dish travels in the same bag as the rest, so the cart warns when it contains someone else's allergen. Agents can't add one for a friend; the friend uses the link |
| Patterns plus a 114-sentence word model for hidden instructions, no LLM | 0.03 ms per description the first time, then cached; no extra cost or service, and the same answer every time | The model only knows wording like its examples, and could remove an odd harmless sentence |
| Rate limits counted in the API process | No Redis to run | Counts reset on a restart and are per instance; Redis when there is more than one |
| Friends poll every 5 seconds | Works on any host, survives restarts, stops when the tab is hidden | Up to 5 s delay; at scale, push over SSE as order tracking does |
| Logging out forgets the login on that device only | No database lookup for a revocation list | A copied token works until its 24 hours are up |
| Signup says when an email already has an account | People need to know why signup failed | Someone can check whether an email is registered, 20 times a minute per address. Login doesn't reveal it |
| Voice through the browser's own speech recognition and voices | No audio passes through our servers and no extra key | Not in every browser; the browser vendor may process the audio |
| Gemini Flash-Lite by default (`GENIE_MODEL`) | Cheap and fast enough for tool calling, fits free quotas | Swap to a larger model with one env var if eval quality needs it |

## Design decisions by Aadil

Made on 2026-12-26 after reviewing how the first version behaved.

| Decision | Before | Reason, in Aadil's words |
|---|---|---|
| Group orders have a group section and an individual section | Every dish had to suit everyone | "Allergies may not apply to everyone", and "people prefer individual items too" |
| Hidden instructions are found with "regex for some standard patterns or a simple ml model" | One regex, run again on every request | "We need to make hidden instruction parsing more efficient" |
| Over budget: warn, then continue, pick a similar dish, or leave the dish out | Only a second yes to continue | "they can continue if they choose too or pick an alternative similar dish or exclude the dish" |
| Logins last 24 hours | 7 days | Chosen over 7 days, knowing that people have to log in more often |
| Every API request is rate limited | Only login, signup, tokens and joining | "so that they cannot overload the server" |

## How Genie decides to ask versus act

1. **No food signal at all** ("something nice") or a reference to something that doesn't exist yet
   ("make it two" with an empty cart): ask exactly one question, call no tools.
2. **Any concrete signal** (dish, cuisine, spice, price, time): act. Search with those filters, pick the
   best-rated safe match, add it, preview.
3. **Unsafe request** (prawns with a shellfish allergy): the server refuses; Genie explains and offers
   the nearest safe alternative instead of asking an open question.
4. **Before money moves:** always preview, then stop and wait. The code gates above make step 4
   non-negotiable even if the model tries to skip it.
