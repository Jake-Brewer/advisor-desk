---
name: rebalance-review
description: Review how far a client's portfolio has moved from its target mix. Use when asked about rebalancing, drift or allocation for a named client.
---

# Rebalance review

1. Call find_client with the name. If there is not exactly one match, ask which client.
2. Call get_client and get_positions.
3. Show a table: asset class, actual, target, drift, amount to return to target, over the limit or not.
   Use only the numbers the tools return. Never calculate or estimate your own.
4. List what is missing before anyone could act: risk tolerance if it is not on file, account types and
   tax lots (so the tax cost of selling is unknown), and holdings by security.
5. This is a review for the advisor, not a recommendation. Name no securities and propose no trades.
