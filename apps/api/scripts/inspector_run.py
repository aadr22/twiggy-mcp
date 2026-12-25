"""Place one order with the official MCP Inspector (a client we didn't write) and record each step.

Usage: uv run python scripts/inspector_run.py [API URL] > ../../docs/MCP_INSPECTOR_RUN.md
"""
from __future__ import annotations

import json
import subprocess
import sys
import urllib.request
from datetime import UTC, datetime

INSPECTOR = "@modelcontextprotocol/inspector@2.20.0"
PROFILE = {"diet": "veg", "allergens": ["peanut"], "city": "Bengaluru", "budget": 500}


def new_token(api: str) -> str:
    request = urllib.request.Request(f"{api}/api/eval/token", json.dumps(PROFILE).encode(),
                                     {"content-type": "application/json"})
    with urllib.request.urlopen(request, timeout=90) as response:
        return json.load(response)["token"]


def inspect(api: str, token: str, *args: str) -> dict:
    command = ["npx", "-y", INSPECTOR, "--cli", f"{api}/mcp", "--transport", "http",
               "--header", f"Authorization: Bearer {token}", *args]
    output = subprocess.run(command, capture_output=True, text=True, timeout=120, check=False).stdout
    if not output.strip():
        raise SystemExit("MCP Inspector returned nothing: is the API running?")
    return json.JSONDecoder().raw_decode(output.lstrip())[0]


def main() -> None:
    api = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8765").rstrip("/")
    token = new_token(api)

    def call(tool: str, summary, **args: object) -> dict:
        flags = [part for k, v in args.items() for part in ("--tool-arg", f"{k}={v}")]
        result = inspect(api, token, "--method", "tools/call", "--tool-name", tool, *flags)
        shown = ", ".join(f"{k}={v}" for k, v in args.items()) or "none"
        if result.get("isError"):
            error = json.loads(result["content"][0]["text"].split(": ", 1)[1])
            print(f"| `{tool}` | {shown} | **Refused:** `{error['error']}`. {error['message']} |")
            return error
        data = result["structuredContent"]
        print(f"| `{tool}` | {shown} | {summary(data)} |")
        return data

    print(f"# An order through MCP Inspector\n\nRecorded {datetime.now(UTC):%Y-%m-%d %H:%M} UTC against `{api}/mcp` "
          f"with `{INSPECTOR}`.\nProfile: `{json.dumps(PROFILE)}`. Repeat it with "
          "`apps/api/scripts/inspector_run.py`.\n")
    tools = inspect(api, token, "--method", "tools/list")["tools"]
    typed = sum(1 for t in tools if t.get("inputSchema") and t.get("outputSchema"))
    names = ", ".join(f"`{t['name']}`" for t in tools)
    print(f"`tools/list` returned {len(tools)} tools, {typed} with typed input and output: "
          f"{names}.\n\n| Tool | Arguments | Result |\n|---|---|---|")

    call("place_order", str, confirmation_id="made-up")
    call("add_to_cart", str, dish_id="D0002")
    found = call("search_restaurants", lambda d: f"{len(d['results'])} restaurants with safe dishes",
                 max_price=300, min_spice=3, max_eta_minutes=30)
    dish = found["results"][0]["matching_dishes"][0]
    call("get_menu", lambda d: f"{len(d['dishes'])} dishes, {sum(x['safe_for_you'] for x in d['dishes'])} safe",
         restaurant_id=dish["restaurant_id"])
    call("add_to_cart", lambda d: f"{d['items'][0]['name']}, ₹{d['total']}", dish_id=dish["id"])
    call("view_cart", lambda d: f"₹{d['total']}, about {d['eta_minutes']} min")
    preview = call("preview_order", lambda d: f"₹{d['cart']['total']}, confirmation id issued")
    order = call("place_order", lambda d: f"{d['status']}, ₹{d['total']}", confirmation_id=preview["confirmation_id"])
    call("place_order", str, confirmation_id=preview["confirmation_id"])
    call("track_order", lambda d: d["status"], order_id=order["order_id"])
    call("cancel_order", lambda d: d["status"], order_id=order["order_id"])


if __name__ == "__main__":
    main()
