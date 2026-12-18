# Phase 2 deterministic engine

## Profile

`phase2-deterministic-v1` is an intentionally limited fictional policy profile. It is not a universal model of Indian insurer settlement methodology. The engine accepts only typed rules and never evaluates expressions supplied by documents or users.

Money is stored as integer paise. Ratio and percentage calculations use `Decimal`; ratio-derived paise use `ROUND_HALF_UP` to the nearest paise. API results remain integer paise, with coverage expressed as basis points.

## Execution order

1. Gross line-item expenses.
2. Explicit exclusions.
3. Room-rent eligibility.
4. Configured proportionate deductions.
5. Treatment sub-limits.
6. Fixed deductible.
7. Co-payment.
8. Remaining coverage ceiling.
9. Patient expense and exact reconciliation.

The engine asserts `insurer contribution + patient expense = total hospital expenses` and verifies that aggregate deductions reconcile to patient expense. Hypothetical simulations never mutate the input policy.

## Supported rules

`ROOM_RENT_LIMIT`, `PROPORTIONATE_DEDUCTION`, `EXCLUDED_EXPENSE`, `TREATMENT_SUBLIMIT`, `DEDUCTIBLE`, `COPAYMENT`, and `REMAINING_COVERAGE_LIMIT` are supported with validated ordering and clause references. Unsupported real-world conditions such as waiting periods, restoration benefits, medical necessity, network-dependent coverage, and pre-existing disease determination remain manual-review boundaries.

## Data flow

```mermaid
flowchart LR
  P[Validated policy model] --> E[Deterministic rule engine]
  H[Validated hospital estimate] --> E
  E --> T[Calculation trace]
  E --> R[Reconciled simulation result]
  T --> UI[Evidence workspace]
  R --> UI
  G[Future Gemini structured output] -. validated mapping only .-> P
```

## API examples

```bash
curl http://localhost:8000/api/v1/engine/capabilities
curl -X POST http://localhost:8000/api/v1/simulations/calculate -H 'Content-Type: application/json' -d '{"use_demo_policy":true,"estimate":{"estimate_id":"demo","room_category":"Deluxe Room","daily_room_cost_paise":800000,"chargeable_days":5,"line_items":[{"line_item_id":"room","description":"Room","category":"room","amount_paise":4000000},{"line_item_id":"treatment","description":"Treatment","category":"treatment","amount_paise":12000000},{"line_item_id":"consumables","description":"Consumables","category":"consumables","amount_paise":1000000}]}}'
```

The benchmark returns `7200000` paise insurer contribution and `9800000` paise patient expense for Deluxe Room; the standard-room benchmark returns `12600000` and `2400000`.

Sensitivity evaluates each bounded value independently against a deep-copied baseline. It is deterministic scenario analysis, not a confidence interval, forecast, or Monte Carlo model.

