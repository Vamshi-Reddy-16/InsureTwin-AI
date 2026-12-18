# Phase 7 local performance benchmarks

Measurements are local-only on the configured Python 3.12.16 environment and
are not throughput claims. The financial engine used 1,000 sequential scenarios:
median 0.033 ms, P95 0.037 ms, zero errors. Lexical retrieval used 50 sequential
queries over eight chunks; median and P95 are recorded in
`backend/evaluation/results/offline_summary.json`.

No external Gemini, ADK or embedding load test was performed. Authentication,
database and HTTP concurrency benchmarks remain future work because this local
prototype has no production deployment profile; those numbers must be measured
against the eventual database, storage and network topology.
