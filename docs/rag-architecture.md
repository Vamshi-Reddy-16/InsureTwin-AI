# RAG architecture

The initial corpus is deliberately small and policy-scoped. Approved policy clauses and approved source pages are represented as clause-aware chunks. The synthetic demo is indexed under version `demo` for offline use.

```mermaid
flowchart TD
  P[Approved policy version] --> K[Clause-aware chunker]
  K --> M[SQLite metadata]
  K --> H[Content hash cache]
  H --> V[Gemini embedding vector]
  M --> L[Lexical ranking]
  V --> S[Cosine ranking]
  L --> R[Reciprocal rank fusion]
  S --> R
  R --> F[Policy/version filtered passages]
```

The live embedding model is `gemini-embedding-001` with 3072 dimensions. `gemini-embedding-2` was also checked against the configured project and returned 3072 dimensions, but `001` is used for this text-only first implementation. Gemini's documented retrieval task prefix is applied to embeddings. Vectors are cached by content hash and model; unchanged chunks are not re-embedded.

Search uses lexical token overlap plus exact clause-ID bonus and cosine similarity when compatible vectors exist. Reciprocal rank fusion uses `1/(60+rank)`. A lexical-only result is explicitly labelled; similarity is not treated as probability or factual confidence.

Deletion safety is enforced at retrieval time by checking the source document's current status and file existence. Re-indexing an approved version deletes its current rows. A deleted document may leave cache bytes until local database cleanup, but those vectors have no retrievable active-document metadata and are never returned.

