# An order through MCP Inspector

Recorded 2026-12-25 15:36 UTC against `http://127.0.0.1:8765/mcp` with `@modelcontextprotocol/inspector@2.20.0`.
Profile: `{"diet": "veg", "allergens": ["peanut"], "city": "Bengaluru", "budget": 500}`. Repeat it with `apps/api/scripts/inspector_run.py`.

`tools/list` returned 11 tools, 11 with typed input and output: `search_restaurants`, `get_menu`, `add_to_cart`, `update_cart_item`, `set_group`, `view_cart`, `preview_order`, `place_order`, `track_order`, `cancel_order`, `get_order_history`.

| Tool | Arguments | Result |
|---|---|---|
| `place_order` | confirmation_id=made-up | **Refused:** `invalid_confirmation`. Unknown confirmation id. Call preview_order first. |
| `add_to_cart` | dish_id=D0002 | **Refused:** `diet_violation`. Chettinad Chicken (nonveg) is not allowed for a veg diet. |
| `search_restaurants` | max_price=300, min_spice=3, max_eta_minutes=30 | 3 restaurants with safe dishes |
| `get_menu` | restaurant_id=R085 | 25 dishes, 20 safe |
| `add_to_cart` | dish_id=D2114 | Mysore Masala Dosa (Regular), ₹272 |
| `view_cart` | none | ₹272, about 24 min |
| `preview_order` | none | ₹272, confirmation id issued |
| `place_order` | confirmation_id=c863c664498449fcb9fef6dd526b6f4a | PLACED, ₹272 |
| `place_order` | confirmation_id=c863c664498449fcb9fef6dd526b6f4a | **Refused:** `confirmation_used`. This confirmation id was already used. |
| `track_order` | order_id=264b295abf3b4f19a29b91ad3022ec39 | PLACED |
| `cancel_order` | order_id=264b295abf3b4f19a29b91ad3022ec39 | CANCELLED |
