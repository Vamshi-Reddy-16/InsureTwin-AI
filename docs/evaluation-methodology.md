# Phase 7 evaluation methodology

The offline command is:

```bash
cd backend
/opt/anaconda3/envs/insuretwin/bin/python -m evaluation.runner
```

It uses seed `20261218`, dataset version `phase7-synthetic-v1`, the
`phase2-deterministic-v1` engine and local synthetic fixtures. It makes zero
Gemini, ADK or embedding-provider requests. Financial tests execute the real
engine over 1,000 generated scenarios and compare two independent golden
benchmarks. Retrieval uses 50 labelled queries over eight demo policy chunks;
the offline track is lexical-only. Document, agent and claim tracks are typed
contract fixtures and are explicitly not live-model accuracy.

Metrics include exact monetary invariants, Precision/Recall/MRR/nDCG@5,
schema/evidence validity, typed-tool completion, discrepancy precision/recall/F1
and local median/P95 latency. Results are written to
`backend/evaluation/results/offline_summary.json` and served by
`/api/v1/evaluation/summary`.
