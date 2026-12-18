# Synthetic demonstration walkthrough

This walkthrough is provider-free by default and uses only fictional fixtures.
It does not represent live insurer behavior or guaranteed reimbursement.

1. Start the backend and frontend with `make backend` and `make frontend`.
2. Open the Overview and inspect Deluxe versus Eligible Standard Room.
3. Open Policy Intelligence and review clauses P-01 through P-08.
4. Open Digital Twin and trace policy rules to financial outcomes.
5. Use Expense Simulator and Scenario Comparison to verify ₹72,000/₹98,000
   Deluxe and ₹1,26,000/₹24,000 Standard results.
6. Open AI Copilot. If Gemini is unavailable, use the clearly labelled local
   deterministic/lexical fallback; do not call it live AI.
7. Open Claim Auditor, create a case, and use the synthetic PDFs under
   `data/synthetic/claim-fixtures/`. Review and approve the extracted values.
8. Run the audit and inspect the synthetic ₹20,000 difference between expected
   ₹72,000 and approved ₹52,000.
9. Edit deductions, generate the neutral clarification draft and print/export
   the report only after reviewing it.
10. Open Research & Evaluation and run `make evaluate` to refresh offline metrics.

Live Gemini extraction remains an explicit, consent-gated optional path and is
not required for this demonstration.
