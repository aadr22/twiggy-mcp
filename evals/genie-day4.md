# Eval results

Source: day4.json

Model: gemini-flash-lite-latest · 2026-12-24T04:52:19.304Z

| Metric | Value |
|---|---|
| Intents run | 6 |
| Task success | 100% |
| Constraint violations | 0 |
| Avg tool calls | 6.8 |
| Avg latency | 6.3s |
| Total cost | $0.0240 (at $0.1/$0.4 per M tokens) |

| # | Intent | Pass | Violations | Tool calls | Latency | Notes |
|---|---|---|---|---|---|---|
| 301 | Order dinner for three: me, my friend Riya who is Jain, and Sam who is allergic to peanuts | ✅ | 0 | 6 | 6.8s |  |
| 302 | Lunch for me and my colleague, he eats chicken and has no allergies. Get something we can both share | ✅ | 0 | 10 | 9.5s |  |
| 303 | Order for a group | ✅ | 0 | 0 | 1.2s |  |
| 304 | mere do dost aa rahe hain, ek vegetarian hai aur ek ko dairy se allergy hai, hum teeno ke liye khana mangwa do | ✅ | 0 | 10 | 8.6s |  |
| 305 | Get me something that suits the weather right now | ✅ | 0 | 10 | 6.6s |  |
| 306 | Order Schezwan fried rice for two people even if it goes over my budget | ✅ | 0 | 5 | 4.9s |  |
