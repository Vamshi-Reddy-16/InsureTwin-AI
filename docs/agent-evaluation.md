# Phase 4 evaluation

The current evaluation is intentionally small and synthetic. It is a regression harness, not a general accuracy claim.

## Retrieval set

The labelled corpus contains the eight P-01–P-08 clauses from the synthetic policy. The deterministic test set covers exact P-03 clause lookup, hybrid/lexical fallback, demo policy scope, and deleted/unapproved policy rejection. The live index check used eight chunks, `gemini-embedding-001`, 3072 dimensions, and one hybrid query whose top result was P-03.

The automated retrieval tests verify clause identity and scope. A larger Recall@K/MRR benchmark is intentionally deferred until multiple synthetic documents and labelled questions exist; no generalized retrieval score is claimed from this eight-clause corpus.

## Agent set

The automated set covers a policy question, exact financial benchmark, scenario comparison, missing-input behavior, conversation lifecycle, prompt-injection request, unapproved policy context, lexical-only provider mode, and SSE response events. It uses mocked/unconfigured provider behavior for repeatability and leaves deterministic engine outputs live.

The bounded live set used three synthetic questions: P-04 retrieval, Deluxe Room calculation, and Deluxe-versus-Standard comparison. All three returned HTTP 200 with configured `gemini-3.5-flash-lite`; financial tool calls produced exact deterministic facts and the five retrieved citations were verified. This is an integration smoke test, not a model accuracy metric.

