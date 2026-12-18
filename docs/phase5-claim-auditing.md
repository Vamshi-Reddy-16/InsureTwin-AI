# Phase 5 claim auditing

Phase 5 adds a local, review-first claim audit workflow. A claim combines a reviewed final hospital bill, a reviewed settlement record and an approved policy profile. The deterministic engine invokes the existing `phase2-deterministic-v1` calculator and stores an immutable audit snapshot as `phase5-claim-audit-v1`.

Lifecycle: `Draft → Human review → Validated → Audited → Archived`.

```mermaid
flowchart LR
  B[Final hospital bill] --> R[Human-reviewed inputs]
  S[Settlement letter] --> R
  P[Approved policy version] --> E[Phase 2 deterministic engine]
  R --> E
  E --> A[Immutable audit snapshot]
  A --> F[Neutral findings + evidence]
  F --> D[Clarification draft / report]
```

The audit is a financial comparison, not a legal determination, fraud label, medical-necessity assessment or promise of reimbursement. Gemini extraction is intentionally separate from the authoritative calculation and must be followed by human approval.

Synthetic ground truth lives in `data/synthetic/claims.json`. Live multimodal extraction remains bounded and consent-gated through the existing document workflow; no live claim extraction is claimed as verified by this phase slice.
