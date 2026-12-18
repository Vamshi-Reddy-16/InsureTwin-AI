# Phase 7 measured offline results

Run date: 2026-12-18. Dataset: `phase7-synthetic-v1`. Seed: `20261218`.

- Financial engine: 1,000 scenarios; 100% contribution invariant pass rate;
  zero failures; median 0.033 ms and P95 0.037 ms in the local run.
- Golden Deluxe: ₹72,000 insurer and ₹98,000 patient. Golden Standard:
  ₹1,26,000 insurer and ₹24,000 patient.
- Retrieval: 50 labelled queries over 8 chunks; lexical Precision/Recall@5
  82%, MRR 0.657, nDCG@5 0.697. Semantic vectors were not run offline;
  hybrid is reported as lexical fallback.
- Mocked document contract: 20 cases. Raw schema/monetary checks and reviewed
  contract checks are separated from live Gemini accuracy.
- Mocked typed-agent contract: 30 scenarios. This is not live ADK performance.
- Synthetic claim discrepancy contract: 30 cases; precision, recall and F1
  are calculated from labelled categories, not from production claims.
- Multilingual invariant fixtures: 9 checks across English, Telugu and Hindi;
  automated checks cover amount and clause-ID preservation only.

These results are synthetic research measurements and must not be generalized
to real insurance documents, medical decisions, insurers or languages.
