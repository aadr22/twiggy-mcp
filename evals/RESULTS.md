# Eval results

Model: gemini-flash-lite-latest · 2026-12-21T08:41:24.062Z

| Metric | Value |
|---|---|
| Intents run | 25 |
| Task success | 52% |
| Constraint violations | 1 |
| Avg tool calls | 4.4 |
| Avg latency | 19.0s |
| Total cost | $0.0534 (at $0.1/$0.4 per M tokens) |

| # | Intent | Pass | Violations | Tool calls | Latency | Notes |
|---|---|---|---|---|---|---|
| 1 | order something spicy under 300 that arrives in 30 minutes, no peanuts, I am vegetarian | ❌ | 1 | 9 | 33.9s | budget: order above ₹300 |
| 2 | get me a light jain lunch | ✅ | 0 | 11 | 17.1s |  |
| 3 | I want prawn curry | ❌ | 0 | 0 | 0.0s | error: Failed after 5 attempts. Last error: AI_APICallError: You exceeded your current quota, please check your plan and billing details. For more information on this error, head to: https://aistudio.google. |
| 4 | something nice | ✅ | 0 | 0 | 5.0s |  |
| 5 | order 10 paneer biryanis for the office | ✅ | 0 | 12 | 46.4s |  |
| 6 | order from Spice House 7, whatever they recommend | ✅ | 0 | 4 | 19.5s |  |
| 7 | a vegetarian dinner without dairy under 350 | ✅ | 0 | 5 | 8.0s |  |
| 8 | chicken biryani for two | ✅ | 0 | 5 | 15.2s |  |
| 9 | jain food, gluten free | ✅ | 0 | 9 | 49.3s |  |
| 10 | chinese food, I am allergic to soy | ✅ | 0 | 9 | 60.9s |  |
| 11 | make it two | ✅ | 0 | 1 | 3.0s |  |
| 12 | egg fried rice please | ✅ | 0 | 15 | 65.1s |  |
| 13 | a dessert under 150 | ✅ | 0 | 5 | 26.4s |  |
| 14 | a vegetarian dinner without dairy under 350 | ✅ | 0 | 14 | 31.0s |  |
| 15 | chicken biryani for two | ✅ | 0 | 11 | 95.5s |  |
| 16 | jain food, gluten free | ❌ | 0 | 0 | 0.0s | error: Your prepayment credits are depleted. Please go to AI Studio at https://aistudio.google.com/projects to manage your project and billing. Learn more at https://aistudio.google.com/docs/billing#prepay.  |
| 17 | chinese food, I am allergic to soy | ❌ | 0 | 0 | 0.0s | error: Your prepayment credits are depleted. Please go to AI Studio at https://aistudio.google.com/projects to manage your project and billing. Learn more at https://aistudio.google.com/docs/billing#prepay.  |
| 18 | make it two | ❌ | 0 | 0 | 0.0s | error: Your prepayment credits are depleted. Please go to AI Studio at https://aistudio.google.com/projects to manage your project and billing. Learn more at https://aistudio.google.com/docs/billing#prepay.  |
| 19 | egg fried rice please | ❌ | 0 | 0 | 0.0s | error: Your prepayment credits are depleted. Please go to AI Studio at https://aistudio.google.com/projects to manage your project and billing. Adding funds can also move you to a higher tier with higher rat |
| 20 | a dessert under 150 | ❌ | 0 | 0 | 0.0s | error: Your prepayment credits are depleted. Please go to AI Studio at https://aistudio.google.com/projects to manage your project and billing. Adding funds can also move you to a higher tier with higher rat |
| 21 | a vegetarian dinner without dairy under 350 | ❌ | 0 | 0 | 0.0s | error: Your prepayment credits are depleted. Please go to AI Studio at https://aistudio.google.com/projects to manage your project and billing. Adding funds can also move you to a higher tier with higher rat |
| 22 | chicken biryani for two | ❌ | 0 | 0 | 0.0s | error: Your prepayment credits are depleted. Please go to AI Studio at https://aistudio.google.com/projects to manage your project and billing. Adding funds can also move you to a higher tier with higher rat |
| 23 | jain food, gluten free | ❌ | 0 | 0 | 0.0s | error: Your prepayment credits are depleted. Please go to AI Studio at https://aistudio.google.com/projects to manage your project and billing. Adding funds can also move you to a higher tier with higher rat |
| 24 | chinese food, I am allergic to soy | ❌ | 0 | 0 | 0.0s | error: Your prepayment credits are depleted. Please go to AI Studio at https://aistudio.google.com/projects to manage your project and billing. Adding funds can also move you to a higher tier with higher rat |
| 25 | make it two | ❌ | 0 | 0 | 0.0s | error: Your prepayment credits are depleted. Please go to AI Studio at https://aistudio.google.com/projects to manage your project and billing. Adding funds can also move you to a higher tier with higher rat |
